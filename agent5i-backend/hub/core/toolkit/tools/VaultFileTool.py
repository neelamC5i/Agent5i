import logging
from typing import Any, Optional, Type

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from user_files.azure_storage import (
    AzureStorageNotConfigured,
    download_knowledge_base_file_to_local,
    list_user_files,
    normalize_knowledge_base_file_arg,
)

logger = logging.getLogger(__name__)


class VaultFileInput(BaseModel):
    """Input for listing or selecting a Vault file."""

    file_name: Optional[str] = Field(
        None,
        description=(
            "Vault file: use the display name (e.g. report.csv) or full blob path "
            "users/{user_id}/report.csv as returned by the UI dropdown. "
            "Leave empty to list available files first."
        ),
    )


class VaultFileTool(BaseTool):
    """
    Lists files in the user's Vault (Azure users/{user_id}/...) or downloads a
    selected file to a local path for LoadCsvTool, LoadExcelTool, etc.
    """

    name: str = "VaultFileTool"
    description: str = (
        "Lists files in the user's Vault (Azure users/{user_id}/...) or downloads "
        "a selected file to a local path for LoadCsvTool, LoadExcelTool, etc."
    )
    args_schema: Type[BaseModel] = VaultFileInput
    user_id: Optional[str] = None

    def _run(self, file_name: Optional[str] = None, **kwargs: Any) -> dict[str, Any]:
        uid_raw = kwargs.get("user_id") or self.user_id
        if not uid_raw:
            return {
                "success": False,
                "message": "user_id is required to access Vault files.",
                "metainfo": {"error": "missing user_id"},
            }
        try:
            user_id = int(uid_raw)
        except (TypeError, ValueError):
            return {
                "success": False,
                "message": f"Invalid user_id: {uid_raw!r}",
                "metainfo": {"error": "invalid user_id"},
            }

        meta_tail = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
        }

        try:
            if file_name is None or (isinstance(file_name, str) and not file_name.strip()):
                files = list_user_files(user_id)
                slim = [
                    {
                        "name": f["name"],
                        "size": f.get("size"),
                        "blob_name": f["blob_name"],
                    }
                    for f in files
                ]
                msg = (
                    f"{len(slim)} file(s) in Vault. "
                    "Call again with file_name set to a listed blob_name or name to download it."
                )
                if not slim:
                    msg = "No files in Vault. Upload files in the Vault UI first."
                return {
                    "success": True,
                    "message": msg,
                    "files": slim,
                    "metainfo": meta_tail,
                }

            logical_name = normalize_knowledge_base_file_arg(user_id, file_name)
            result = download_knowledge_base_file_to_local(user_id, logical_name)
            return result

        except AzureStorageNotConfigured as e:
            return {
                "success": False,
                "message": str(e),
                "metainfo": {**meta_tail, "error": "storage_not_configured"},
            }
        except ValueError as e:
            return {
                "success": False,
                "message": str(e),
                "metainfo": {**meta_tail, "error": "invalid_filename"},
            }
        except FileNotFoundError as e:
            return {
                "success": False,
                "message": str(e),
                "metainfo": {**meta_tail, "error": "not_found"},
            }
        except Exception as e:
            logger.exception("VaultFileTool failed")
            return {
                "success": False,
                "message": f"Vault error: {e}",
                "metainfo": {**meta_tail, "error": str(e)},
            }

    async def _arun(self, file_name: Optional[str] = None, **kwargs: Any) -> dict[str, Any]:
        return self._run(file_name=file_name, **kwargs)
