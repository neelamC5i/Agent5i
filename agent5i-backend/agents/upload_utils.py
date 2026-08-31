"""Try Me chat file uploads — validation and storage under static/users/{user_id}/."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import BinaryIO, Iterable, Sequence

from django.conf import settings

TRY_ME_MAX_FILES = 5

TRY_ME_IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {
        "png",
        "jpg",
        "jpeg",
        "webp",
        "gif",
        "svg",
        "bmp",
        "tif",
        "tiff",
        "heic",
        "heif",
    }
)

TRY_ME_ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {
        # images
        "png",
        "jpg",
        "jpeg",
        "webp",
        "gif",
        "svg",
        # documents
        "pdf",
        "doc",
        "docx",
        "ppt",
        "pptx",
        "txt",
        "md",
        # spreadsheets / data
        "csv",
        "tsv",
        "xlsx",
        "xls",
        "json",
    }
)

TRY_ME_EXTENSION_MIME_HINTS: dict[str, frozenset[str]] = {
    "png": frozenset({"image/png"}),
    "jpg": frozenset({"image/jpeg", "image/jpg"}),
    "jpeg": frozenset({"image/jpeg", "image/jpg"}),
    "webp": frozenset({"image/webp"}),
    "gif": frozenset({"image/gif"}),
    "svg": frozenset({"image/svg+xml"}),
    "pdf": frozenset({"application/pdf"}),
    "doc": frozenset({"application/msword"}),
    "docx": frozenset(
        {
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        }
    ),
    "ppt": frozenset({"application/vnd.ms-powerpoint"}),
    "pptx": frozenset(
        {
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        }
    ),
    "txt": frozenset({"text/plain"}),
    "md": frozenset({"text/plain", "text/markdown"}),
    "csv": frozenset({"text/csv", "application/csv", "text/plain"}),
    "tsv": frozenset({"text/tab-separated-values", "text/plain"}),
    "xlsx": frozenset(
        {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }
    ),
    "xls": frozenset({"application/vnd.ms-excel"}),
    "json": frozenset({"application/json", "text/json"}),
}


def try_me_max_file_bytes() -> int:
    return int(getattr(settings, "TRY_ME_MAX_FILE_BYTES", 50 * 1024 * 1024))


def file_extension(name: str) -> str:
    base = os.path.basename((name or "").strip())
    if "." not in base:
        return ""
    return base.rsplit(".", 1)[-1].lower()


def validate_upload_file(uploaded_file, *, content_type: str | None = None) -> None:
    """Raise ValueError if the upload is not allowed."""
    name = getattr(uploaded_file, "name", None) or ""
    ext = file_extension(name)
    if ext not in TRY_ME_ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(TRY_ME_ALLOWED_EXTENSIONS))
        raise ValueError(
            f"File type '.{ext or '?'}' is not allowed. Allowed types: {allowed}"
        )

    size = getattr(uploaded_file, "size", None)
    if size is None and hasattr(uploaded_file, "seek") and hasattr(uploaded_file, "tell"):
        pos = uploaded_file.tell()
        uploaded_file.seek(0, os.SEEK_END)
        size = uploaded_file.tell()
        uploaded_file.seek(pos)

    max_bytes = try_me_max_file_bytes()
    if size is not None and size > max_bytes:
        mb = max_bytes // (1024 * 1024)
        raise ValueError(f"File exceeds maximum size of {mb} MB")

    mime = (content_type or getattr(uploaded_file, "content_type", None) or "").split(";")[0].strip().lower()
    if mime and ext in TRY_ME_EXTENSION_MIME_HINTS:
        hints = TRY_ME_EXTENSION_MIME_HINTS[ext]
        if mime not in hints and not mime.startswith("application/octet-stream"):
            # Browsers often send generic types; only reject clear mismatches
            if mime.startswith("image/") and ext not in {"png", "jpg", "jpeg", "webp", "gif", "svg"}:
                raise ValueError(f"Content type {mime!r} does not match extension .{ext}")


def user_upload_dir(user_id: int) -> Path:
    """Absolute path under BASE_DIR/static/users/{user_id}/ (not process CWD)."""
    path = Path(settings.BASE_DIR) / "static" / "users" / str(user_id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _unique_disk_path(user_dir: Path, original_name: str) -> Path:
    safe = os.path.basename((original_name or "upload").strip()) or "upload"
    safe = safe.replace(" ", "")
    target = user_dir / safe
    if not target.exists():
        return target
    stem = target.stem
    suffix = target.suffix
    for i in range(1, 1000):
        candidate = user_dir / f"{stem}_{i}{suffix}"
        if not candidate.exists():
            return candidate
    raise ValueError("Could not allocate a unique filename")


def save_uploaded_file(user_id: int, uploaded_file) -> str:
    """Validate and save one uploaded file; return absolute path string."""
    validate_upload_file(uploaded_file)
    user_dir = user_upload_dir(user_id)
    disk_path = _unique_disk_path(user_dir, uploaded_file.name)
    with open(disk_path, "wb+") as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)
    return str(disk_path)


def save_uploaded_files_parallel(user_id: int, uploaded_files: Sequence) -> list[str]:
    """Save multiple uploads concurrently (legacy multipart execute path)."""
    files = list(uploaded_files)[:TRY_ME_MAX_FILES]
    if len(uploaded_files) > TRY_ME_MAX_FILES:
        raise ValueError(f"At most {TRY_ME_MAX_FILES} files per request")

    if len(files) == 1:
        return [save_uploaded_file(user_id, files[0])]

    paths: list[str | None] = [None] * len(files)

    def _save_one(idx: int, f) -> tuple[int, str]:
        return idx, save_uploaded_file(user_id, f)

    with ThreadPoolExecutor(max_workers=min(len(files), 5)) as pool:
        futures = [pool.submit(_save_one, i, f) for i, f in enumerate(files)]
        for fut in as_completed(futures):
            idx, path = fut.result()
            paths[idx] = path

    return [p for p in paths if p is not None]


def parse_file_paths_payload(raw) -> list[str]:
    """Parse file_paths from JSON string or list."""
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(p).strip() for p in raw if str(p).strip()]
    if isinstance(raw, str):
        raw = raw.strip()
        if not raw:
            return []
        if raw.startswith("["):
            import json

            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(p).strip() for p in parsed if str(p).strip()]
        return [raw]
    return []


def _normalize_path(path: str) -> Path:
    return Path(path).resolve()


def assert_paths_owned_by_user(user_id: int, paths: Iterable[str]) -> list[str]:
    """Ensure each path is under static/users/{user_id}/ and exists."""
    user_root = _normalize_path(user_upload_dir(user_id))
    resolved: list[str] = []
    for raw in paths:
        p = _normalize_path(raw)
        try:
            p.relative_to(user_root)
        except ValueError:
            raise ValueError(f"Path not allowed: {raw}")
        if not p.is_file():
            raise ValueError(f"File not found: {raw}")
        resolved.append(str(p))
    if len(resolved) > TRY_ME_MAX_FILES:
        raise ValueError(f"At most {TRY_ME_MAX_FILES} files per request")
    return resolved


def partition_file_paths(file_paths: list[str]) -> tuple[list[str], list[str]]:
    """Split paths into (image_paths, non_image_paths)."""
    images: list[str] = []
    others: list[str] = []
    for path in file_paths:
        if file_extension(os.path.basename(path)) in TRY_ME_IMAGE_EXTENSIONS:
            images.append(path)
        else:
            others.append(path)
    return images, others


def path_for_mcp_tools(abs_path: str, user_id: int) -> str:
    """Relative path under static/ for MCP file_ops tools (e.g. users/2/report.xlsx)."""
    p = Path(abs_path).resolve()
    user_root = user_upload_dir(user_id).resolve()
    try:
        rel = p.relative_to(user_root)
        return f"users/{user_id}/{rel.as_posix()}"
    except ValueError:
        return f"users/{user_id}/{p.name}"


def apply_file_paths_to_metadata(metadata: dict, file_paths: list[str], user_id: int | None = None) -> None:
    if not file_paths:
        return
    metadata["file_paths"] = file_paths
    image_paths, other_paths = partition_file_paths(file_paths)
    if image_paths:
        metadata["uploaded_image_paths"] = image_paths
    if other_paths:
        metadata["file_path"] = other_paths[0]
        if user_id is not None:
            metadata["file_path_mcp"] = path_for_mcp_tools(other_paths[0], user_id)
    elif file_paths:
        metadata["file_path"] = file_paths[0]


def enrich_input_params_with_file_paths(
    input_params: list,
    file_paths: list[str],
    user_id: int,
) -> None:
    """Map Try Me uploads onto agent input_variables (file fields + vision images)."""
    if not file_paths:
        return
    image_paths, other_paths = partition_file_paths(file_paths)
    for ip_obj in input_params:
        if ip_obj.get("field_type") != "file":
            continue
        if other_paths:
            ip_obj["input"] = path_for_mcp_tools(other_paths[0], user_id)
        elif image_paths:
            # Do not point a generic file input at an image path.
            pass
    if image_paths:
        for ip_obj in input_params:
            if ip_obj.get("name") == "images":
                existing = ip_obj.get("input")
                merged = list(existing) if isinstance(existing, list) else []
                for p in image_paths:
                    if p not in merged:
                        merged.append(p)
                ip_obj["input"] = merged
                return
        input_params.append({"name": "images", "input": list(image_paths), "field_type": "hidden"})


def augment_user_input_with_file_paths(user_input: str, file_paths: list[str]) -> str:
    if not file_paths:
        return user_input
    if len(file_paths) == 1:
        return user_input
    block = "Uploaded files (paths):\n" + "\n".join(f"- {p}" for p in file_paths)
    if str(user_input).strip():
        return f"{user_input}\n\n{block}"
    return block


def file_names_from_paths(file_paths: list[str]) -> list[str]:
    return [os.path.basename(p) for p in file_paths]
