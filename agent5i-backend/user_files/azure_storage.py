import logging
import os
from pathlib import Path
from typing import Any, BinaryIO, Iterator, List

from azure.core.exceptions import AzureError, ResourceNotFoundError
from azure.storage.blob import BlobServiceClient
from django.conf import settings

from utils.common import generate_signed_url

logger = logging.getLogger(__name__)


class AzureStorageNotConfigured(Exception):
    """Raised when Azure blob credentials or container are missing."""


def user_prefix(user_id: int) -> str:
    return f"users/{user_id}/"


def _connection_string() -> str | None:
    name = getattr(settings, "AZURE_STORAGE_ACCOUNT_NAME", None)
    key = getattr(settings, "AZURE_STORAGE_ACCOUNT_KEY", None)
    if not name or not key:
        return None
    return (
        f"DefaultEndpointsProtocol=https;"
        f"AccountName={name};"
        f"AccountKey={key};"
        f"EndpointSuffix=core.windows.net"
    )


def _container_client():
    conn = _connection_string()
    if not conn:
        raise AzureStorageNotConfigured("Azure blob storage is not configured")
    container = getattr(settings, "AZURE_STORAGE_CONTAINER_NAME", None) or "static"
    if not container:
        raise AzureStorageNotConfigured("Azure container name is not set")
    blob_service = BlobServiceClient.from_connection_string(conn)
    return blob_service.get_container_client(container)


def safe_blob_filename(original_name: str) -> str:
    base = os.path.basename((original_name or "").strip())
    if not base or base in (".", ".."):
        raise ValueError("Invalid or empty filename")
    if os.path.sep in base or (os.path.altsep and os.path.altsep in base):
        raise ValueError("Invalid filename")
    return base.replace(" ", "")


def normalize_knowledge_base_file_arg(user_id: int, raw: str) -> str:
    """
    Normalize what the UI sends as ``file_name`` for VaultFileTool.

    Accepts either the list API's ``blob_name`` (full path ``users/{user_id}/...``)
    or ``name`` (basename). Returns the safe filename segment under the user's
    prefix used for download (``users/{user_id}/{safe_name}``).
    """
    s = (raw or "").strip()
    prefix = user_prefix(user_id)
    if s.startswith(prefix):
        inner = s[len(prefix) :].strip()
        if not inner:
            raise ValueError("Invalid Vault file path")
        return safe_blob_filename(os.path.basename(inner))
    return safe_blob_filename(s)


def upload_user_file(user_id: int, uploaded_file: BinaryIO, original_name: str) -> dict[str, Any]:
    """
    Upload a file to users/{user_id}/{safe_name} in the configured container.

    Returns a dict with blob_name, name (display filename), size, content_type.
    """
    safe_name = safe_blob_filename(original_name)
    blob_name = f"{user_prefix(user_id)}{safe_name}"
    container_client = _container_client()
    blob_client = container_client.get_blob_client(blob_name)

    try:
        uploaded_file.seek(0)
    except (OSError, AttributeError):
        pass

    chunk_size = 4 * 1024 * 1024

    def chunks() -> Iterator[bytes]:
        while True:
            block = uploaded_file.read(chunk_size)
            if not block:
                break
            yield block

    size = getattr(uploaded_file, "size", None)
    try:
        if size is not None:
            blob_client.upload_blob(uploaded_file, overwrite=True, length=size)
        else:
            blob_client.upload_blob(chunks(), overwrite=True)
    except AzureError:
        logger.exception("Azure upload failed for %s", blob_name)
        raise

    props = blob_client.get_blob_properties()
    return {
        "blob_name": blob_name,
        "name": safe_name,
        "size": props.size,
        "content_type": props.content_settings.content_type if props.content_settings else None,
    }


def list_user_files(user_id: int) -> List[dict[str, Any]]:
    """List blobs under users/{user_id}/ with optional signed read URLs."""
    prefix = user_prefix(user_id)
    container = getattr(settings, "AZURE_STORAGE_CONTAINER_NAME", None) or "static"
    container_client = _container_client()
    minutes = getattr(
        settings,
        "USER_FILES_SIGNED_URL_EXPIRATION_MINUTES",
        60,
    )

    out: List[dict[str, Any]] = []
    try:
        for blob in container_client.list_blobs(name_starts_with=prefix):
            item = {
                "blob_name": blob.name,
                "name": os.path.basename(blob.name),
                "size": blob.size,
                "last_modified": blob.last_modified.isoformat()
                if blob.last_modified
                else None,
            }
            try:
                item["download_url"] = generate_signed_url(
                    container, blob.name, expiration_minutes=minutes
                )
            except Exception as e:
                logger.warning("Could not generate signed URL for %s: %s", blob.name, e)
            out.append(item)
    except AzureError as e:
        logger.exception("Azure list_blobs failed for prefix %s", prefix)
        raise
    return out


def download_knowledge_base_file_to_local(user_id: int, file_name: str) -> dict[str, Any]:
    """
    Download ``users/{user_id}/{safe_name}`` from blob storage to
    ``static/users/{user_id}/{safe_name}`` under BASE_DIR.

    Returns the same shape as DownloadFromAzureBlobTool on success.
    Raises FileNotFoundError if the blob does not exist.
    Raises ValueError for invalid ``file_name``.
    """
    safe_name = safe_blob_filename(file_name)
    blob_name = f"{user_prefix(user_id)}{safe_name}"
    container_client = _container_client()
    blob_client = container_client.get_blob_client(blob_name)

    base = getattr(settings, "BASE_DIR", None)
    if not base:
        raise RuntimeError("BASE_DIR is not configured")

    target_dir = Path(base) / "static" / "users" / str(user_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    local_path = target_dir / safe_name

    try:
        stream = blob_client.download_blob()
        data = stream.readall()
    except ResourceNotFoundError as e:
        raise FileNotFoundError(
            f"No file named '{safe_name}' in this user's Vault."
        ) from e
    except AzureError:
        logger.exception("Azure download failed for %s", blob_name)
        raise

    with open(local_path, "wb") as out_f:
        out_f.write(data)

    response_path = Path("static") / "users" / str(user_id) / safe_name
    return {
        "success": True,
        "message": str(local_path),
        "file_path": str(local_path),
        "metainfo": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
            "display_path": str(response_path),
            "relative_path": str(response_path),
            "blob_name": blob_name,
        },
    }


def delete_user_blob(user_id: int, blob_name: str) -> None:
    """
    Delete a blob if and only if its name starts with users/{user_id}/.
    Raises PermissionError if the path is outside the user's prefix.
    Raises ResourceNotFoundError if the blob does not exist.
    """
    prefix = user_prefix(user_id)
    if not blob_name or not blob_name.startswith(prefix):
        raise PermissionError("Blob is not in your storage folder")
    container_client = _container_client()
    blob_client = container_client.get_blob_client(blob_name)
    try:
        blob_client.delete_blob()
    except ResourceNotFoundError:
        raise
    except AzureError:
        logger.exception("Azure delete_blob failed for %s", blob_name)
        raise
