"""
Query reframer tool to reframe question based on domain knowledge.
"""

import os
from langchain_core.tools import BaseTool
from hub.core.llm.base import get_llm_instance
from hub.core.toolkit.tools.DownloadFromAzureBlobTool import DownloadFromAzureBlobTool 

from dotenv import load_dotenv

load_dotenv()

def read_file_content(file_path: str) -> str:
    """Read and return the content of a file as a string. Used for providing documentation or schema to agents."""
    try:
        with open(file_path, 'r') as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"

class QueryReframerTool(BaseTool):
    """Query reframer tool to reframe user question based on domain knowledge."""

    name: str = "reframe_query"
    description: str = (
        "Reframe a query based on domain knowledge. " \
        "This tool is useful for improving the quality of question by providing a more focused and relevant question based on the input. " \
        "Input: Original user question. " \
        "Output: Reframed user question."
    )
    
    def _run(
        self,
        query: str,
    ) -> str:
        """Use the tool."""

        metadata = {
            "blob_name": "digi_book_schema.md",
            "container_name": "shared",
            "account_name": os.getenv("AZURE_BLOB_ACCOUNT_NAME"),
            "account_key": os.getenv("AZURE_BLOB_ACCOUNT_KEY"),
        }

        path_meta = DownloadFromAzureBlobTool(metadata)
        path = path_meta['message']
        domain_knowledge = read_file_content(path)

        llm = get_llm_instance(
            model_name="gpt-4o-mini",
        )
        response = llm.invoke(
            "You are a User quetion reframer agent. Your job is to understand the user's natural language question and rephrase it in clear, unambiguous technical language suitable for SQL analysis. "
            f"Reframe the following question based on domain knowledge: {query}"
            f"Here is the domain knowledge: {domain_knowledge}\n"
            "Return ONLY the reframed question, nothing else.\n"
            "IMPORTANT: Ensure the reframed question is specific, clear, and suitable for SQL analysis. "
            "Do not include any additional explanations or context, just the reframed question.\n"
            "Ensure your response is concise and focused on the technical aspects of the question.\n"
        )

        return response.content

    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)