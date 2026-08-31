"""
Holds tool to download files from Azure Blob Storage.
"""

from langchain_core.tools import tool, BaseTool
import os
from hub.core.toolkit.tools.DownloadFromAzureBlobTool import DownloadFromAzureBlobTool


class DownloadFromAzureTool(BaseTool):
    """
    A tool to download file from Azure.
    """
    name: str = "DownloadFromAzure"
    description: str = "Use this tool when you you have to download file from Azure Blob Storage. It returns the local path of the file, which can be used directly."

    def _run(self, blob_name: str) -> str:
        print("--------------------------------------------------------------------", blob_name)
        """
        Args:
            blob_name (str): path of file in azure blob storage.

        Returns:
            str: path of file in local storage, for direct access and/or loading of files.
        """
        try:
            metadata = {
                "blob_name": blob_name,
                "container_name": "shared",
                "account_name": os.environ.get("AZURE_BLOB_ACCOUNT_NAME"),
                "account_key": os.environ.get("AZURE_BLOB_ACCOUNT_KEY"),
            }
            response = DownloadFromAzureBlobTool(metadata)
            return response["message"]

        except Exception as e:
            return f"Error in Downloading from Azure: {str(e)}"

    async def _arun(self, blob_name: str):
        """Use the tool asynchronously."""
        return self._run(blob_name)
