import logging
import os
from pathlib import Path
from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import AzureError
from langchain_core.tools import BaseTool
from typing import Optional, Type
from pydantic import BaseModel, Field

from config.settings import BASE_DIR


USERS_ROOT = Path(BASE_DIR) / "static" / "users"
logger = logging.getLogger(__name__)

class DownloadFromAzureBlobInput(BaseModel):
    """Input schema for Azure Blob download tool"""
    account_name: str = Field(description="Azure Storage account name")
    account_key: str = Field(description="Azure Storage account key")
    container_name: str = Field(description="Azure Blob container name")
    blob_name: str = Field(description="Name of the blob to download")

class DownloadFromAzureBlobTool(BaseTool):
    """A tool for downloading files from Azure Blob Storage"""
    
    name: str = "DownloadFromAzureBlobTool"
    description: str = "Download files from Azure Blob Storage. Provide account_name, account_key, container_name, and blob_name."
    args_schema: Type[BaseModel] = DownloadFromAzureBlobInput
    user_id: Optional[str] = None
    
    def _run(
        self,
        account_name: str,
        account_key: str,
        container_name: str,
        blob_name: str,
        **kwargs
    ) -> dict:
        """
        Download a file from Azure Blob storage.
        
        Args:
            account_name: Azure Storage account name
            account_key: Azure Storage account key
            container_name: Azure Blob container name
            blob_name: Name of the blob to download
        
        Returns:
            str: JSON string containing success status and download path
        """
        try:
            effective_user_id = kwargs.get("user_id") or self.user_id
            # Handle case where blob_name might contain container name prefix (e.g., "static/outputfile.csv")
            # This can happen when the blob_name comes from UploadToAzureBlobTool output which returns "container/blob"
            actual_blob_name = blob_name
            if '/' in blob_name:
                # If blob_name starts with container_name prefix, remove it
                if blob_name.startswith(container_name + '/'):
                    actual_blob_name = blob_name[len(container_name) + 1:]
                else:
                    # Otherwise, just extract the filename part (after last /)
                    actual_blob_name = blob_name.split('/')[-1]
            
            connection_string = (
                f'DefaultEndpointsProtocol=https;'
                f'AccountName={account_name};'
                f'AccountKey={account_key};'
                f'EndpointSuffix=core.windows.net'
            )
            
            blob_service_client = BlobServiceClient.from_connection_string(connection_string)
            container_client = blob_service_client.get_container_client(container_name)
            blob_client = container_client.get_blob_client(actual_blob_name)

            file_name = os.path.basename(actual_blob_name)
            if not effective_user_id:
                logger.warning(
                    "DownloadFromAzureBlobTool invoked without user_id; falling back to 'shared'",
                )
                effective_user_id = "shared"

            target_dir = USERS_ROOT / str(effective_user_id)
            response_path = Path("static") / "users" / str(effective_user_id) / file_name

            target_dir.mkdir(parents=True, exist_ok=True)
            local_path = target_dir / file_name
        
            with open(local_path, "wb") as download_file:
                download_stream = blob_client.download_blob()
                download_file.write(download_stream.readall())

            logger.info(
                "DownloadFromAzureBlobTool downloaded blob: container=%s blob=%s local_path=%s response_path=%s user_id=%s",
                container_name,
                actual_blob_name,
                local_path,
                response_path,
                effective_user_id,
            )
            
            result = {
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
                }
            }
            
            return result
        
        except AzureError as e:
            error_result = {
                "success": False,
                "message": f"Azure Blob Storage error: {str(e)}",
                "metainfo": {"error": f"Azure error: {str(e)}"}
            }
            return error_result
        
        except Exception as e:
            error_result = {
                "success": False,
                "message": f"Unexpected error: {str(e)}",
                "metainfo": {"error": f"Unexpected error: {str(e)}"}
            }
            return error_result
    
    async def _arun(
        self,
        account_name: str,
        account_key: str,
        container_name: str,
        blob_name: str,
        **kwargs,
    ) -> str:
        """Async version of the tool"""
        return self._run(account_name, account_key, container_name, blob_name, **kwargs)