from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import AzureError
from langchain_core.tools import BaseTool
from typing import Any, Type
from pydantic import BaseModel, Field
import ast
import os
import json
import tempfile

class UploadToAzureBlobInput(BaseModel):
    """Input schema for Azure Blob upload tool"""
    account_name: str = Field(description="Azure Storage account name")
    account_key: str = Field(description="Azure Storage account key")
    container_name: str = Field(description="Azure Blob container name")
    blob_name: str = Field(description="Name of the blob to upload")
    local_path: str = Field(
        default="",
        description="Local path of the file to upload (optional if content is provided)",
    )
    content: Any = Field(
        default=None,
        description="JSON object or text to upload when local_path is omitted; written to a temp file",
    )

class UploadToAzureBlobTool(BaseTool):
    """A tool for uploading files to Azure Blob Storage"""
    
    name: str = "UploadToAzureBlobTool"
    description: str = (
        "Upload files to Azure Blob Storage. Provide account_name, account_key, container_name, "
        "blob_name, and either local_path or content (inline JSON/text)."
    )
    args_schema: Type[BaseModel] = UploadToAzureBlobInput
    
    def _run(
        self,
        account_name: str,
        account_key: str,
        container_name: str,
        blob_name: str,
        local_path: str = "",
        content: Any = None,
        **kwargs
    ) -> dict:
        """
        Upload a file to Azure Blob storage.
        
        Args:
            account_name: Azure Storage account name
            account_key: Azure Storage account key
            container_name: Azure Blob container name
            blob_name: Name of the blob to upload
            local_path: Local path of the file to upload
        
        Returns:
            dict: Dictionary containing success status and message
        """
        temp_path: str | None = None
        try:
            if not container_name:
                raise ValueError("Please specify a container name.")

            def _content_to_body(c: Any) -> str:
                if c is None:
                    return ""
                if isinstance(c, (dict, list)):
                    return json.dumps(c, indent=2, default=str)
                if isinstance(c, str):
                    return c.strip()
                return str(c).strip()

            body = _content_to_body(content)
            lp_str = (local_path or "").strip() if isinstance(local_path, str) else ""
            has_local_file = bool(lp_str) and os.path.isfile(lp_str)
            if not has_local_file and body:
                fd, temp_path = tempfile.mkstemp(suffix=".json", prefix="upload_blob_")
                with os.fdopen(fd, "w", encoding="utf-8") as tf:
                    tf.write(body)
                local_path = temp_path
            elif not has_local_file and not (lp_str and lp_str.startswith("[")) and not body:
                raise ValueError(
                    "Provide local_path to an existing file, a list of paths, or non-empty content to upload."
                )

            connection_string = (
                f'DefaultEndpointsProtocol=https;'
                f'AccountName={account_name};'
                f'AccountKey={account_key};'
                f'EndpointSuffix=core.windows.net'
            )
            
            blob_service_client = BlobServiceClient.from_connection_string(connection_string)
            container_client = blob_service_client.get_container_client(container_name)
            
            # Parse local_path if it's a string representation of a list
            # Only try parsing if it looks like a list (starts with '[')
            if isinstance(local_path, str) and local_path.strip().startswith('['):
                try:
                    local_path = ast.literal_eval(local_path)
                except Exception as e:
                    # If parsing fails, keep the original string path
                    print(f'Failed to parse local_path as list, treating as single file path: {e}')
            
            print(local_path)
            
            if isinstance(local_path, list):
                uploaded_blobs = []
                for file_path in local_path:
                    if os.path.isfile(file_path):
                        # Extract the last two parent directory structure
                        path_parts = file_path.split(os.sep)
                        if len(path_parts) >= 3:
                            current_blob_name = os.path.join(path_parts[-3], path_parts[-2], os.path.basename(file_path))
                        else:
                            current_blob_name = os.path.basename(file_path)

                        blob_client = container_client.get_blob_client(current_blob_name)
                        
                        with open(file_path, "rb") as data:
                            blob_client.upload_blob(data, overwrite=True)

                        print(f"File '{file_path}' uploaded to '{current_blob_name}' in container '{container_name}'.")
                        uploaded_blobs.append(f"{container_name}/{current_blob_name}")
                    else:
                        print(f'{file_path} Not found')
                
                message = uploaded_blobs[0] if uploaded_blobs else f"{container_name}/{blob_name}"
            else:
                if not os.path.isfile(local_path):
                    raise FileNotFoundError(f'The file {local_path} was not found locally.')
                
                blob_client = container_client.get_blob_client(blob_name)
                
                with open(local_path, "rb") as data:
                    blob_client.upload_blob(data, overwrite=True)

                print(f"File uploaded to '{blob_name}' in container '{container_name}'.")
                message = f"{container_name}/{blob_name}"

            meta_info = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0,
            }
            
            return {
                "success": True,
                "message": message,
                "metainfo": meta_info
            }
        
        except AzureError as e:
            error_result = {
                "success": False,
                "message": f'error - An error occurred with Azure Blob Storage: {str(e)}',
                "metainfo": {"error": str(e)}
            }
            return error_result
        
        except FileNotFoundError as e:
            error_result = {
                "success": False,
                "message": f'error - The file was not found locally: {str(e)}',
                "metainfo": {"error": str(e)}
            }
            return error_result
        
        except Exception as e:
            error_result = {
                "success": False,
                "message": f'error - An unexpected error occurred: {str(e)}',
                "metainfo": {"error": str(e)}
            }
            return error_result
        finally:
            if temp_path and os.path.isfile(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

    async def _arun(
        self,
        account_name: str,
        account_key: str,
        container_name: str,
        blob_name: str,
        local_path: str = "",
        content: Any = None,
        **kwargs,
    ) -> dict:
        """Async version of the tool"""
        return self._run(
            account_name, account_key, container_name, blob_name, local_path, content, **kwargs
        )
