"""
Business Analyst tool provides the required functionality to answer user queries based on domain knowledge.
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

class BusinessAnalystTool(BaseTool):
    """Business Analyst tool to provide relevant information to answer user queries."""

    name: str = "businees_analyst_tool"
    description: str = (
        "Business Analyst tool to provide relevant information to answer user queries. "
        "Input: Reframed user query. "
        "Output: Technical business information such as database schema, tables, columns, and business rules."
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
            "You are a Business Analysis Agent. Given a reframed technical query, use the domain knowledge provided below as a source of truth for database schema, tables, columns, and business rules. "
            "Output your analysis in a concise format, listing only the relevant tables, columns, and business rules."
            f"Here is the user query: {query}"
            f"Here is the domain knowledge: {domain_knowledge}\n"
            "Return ONLY the business analysis, which should include:\n"
            "- A list of relevant tables and columns that can be used to answer the query.\n"
            "- Any business rules or constraints that apply to the data.\n"
            "- A brief explanation of how the data can be used to answer the query.\n"
            "IMPORTANT: Do NOT return any additional explanations or context, just the business analysis.\n"
            "Ensure your response is concise and focused on the technical aspects of the query.\n"
        )

        return response.content

    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)