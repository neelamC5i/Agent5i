"""
SQL Runner Tool to run SQL queries against a database.
"""

import os
from langchain_core.tools import BaseTool
from hub.core.llm.base import get_llm_instance
import sqlite3
from hub.core.toolkit.tools.DownloadFromAzureBlobTool import DownloadFromAzureBlobTool 

from dotenv import load_dotenv

load_dotenv()

def sqlite_tool(query: str) -> str:
    """Execute a SQL query on the digibook.db SQLite database and return the results as a string. Expects only a SQL query from the user."""
    
    metadata = {
        "blob_name": "digibook.db",
        "container_name": "shared",
        "account_name": os.getenv("AZURE_BLOB_ACCOUNT_NAME"),
        "account_key": os.getenv("AZURE_BLOB_ACCOUNT_KEY"),
    }

    path_meta = DownloadFromAzureBlobTool(metadata)
    db_path = path_meta['message']

    if not query.strip():
        return "No SQL query provided."
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        print(f"Executing query: {query}")
        cursor.execute(query)
        # Fetch all results
        results = cursor.fetchall()
        # Get column names
        columns = [description[0] for description in cursor.description] if cursor.description else []
        conn.close()
        if not results:
            return "No results found."
        # Format results as a table-like string
        output = '\t'.join(columns) + '\n'
        for row in results:
            output += '\t'.join(str(item) for item in row) + '\n'
        return output.strip()
    except Exception as e:
        return f"Error executing query: {e}" 

class SQLRunnerTool(BaseTool):
    """SQL Runner Tool to run SQL queries against a database."""

    name: str = "sql_runner_tool"
    description: str = (
        "SQL Runner Tool to run SQL queries against a database. "
        "This tool is useful for executing SQL queries and retrieving results. "
        "Input: SQL query to be executed. "
        "Output: Results of the SQL query execution."
    )
    
    def _run(
        self,
        sql_query: str,
    ) -> str:
        """Use the tool."""

        results = sqlite_tool(sql_query)

        llm = get_llm_instance(
            model_name="gpt-4o-mini",
        )
        response = llm.invoke(
            "You are a SQL Runner Agent."
            f"Here are the results of the SQL query:\n{results}\n"
            "When returning query results:\n"
            "1. Always format the results as a proper markdown table with headers and column alignment\n"
            "2. Display the complete table - do not truncate rows or columns\n"
            "3. Use headers that match the column names returned by the query\n"
            "4. For all table results, use three-backtick markdown format with the table inside\n"
            "5. Ensure your response includes the complete formatted table results\n"
            "6. After showing the table, provide a brief 1-2 sentence explanation of what the query results show\n"
        )

        return response.content

    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)