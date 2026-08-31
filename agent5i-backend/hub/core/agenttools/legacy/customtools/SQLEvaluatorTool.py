"""
SQL Evaluator Tool to evaluate generated SQL query for correctness and performance.
"""

import os
from langchain_core.tools import BaseTool
from hub.core.llm.base import get_llm_instance

from dotenv import load_dotenv

load_dotenv()

class SQLEvaluatorTool(BaseTool):
    """SQL Evaluator Tool to evaluate generated SQL query for correctness and performance."""

    name: str = "sql_evaluator_tool"
    description: str = (
        "SQL Evaluator Tool to evaluate generated SQL query for correctness and performance. "
        "This tool is useful for validating SQL queries, checking for syntax errors, and ensuring performance optimization. "
        "Input: Generated SQL query. "
        "Output: Evaluation report including correctness, performance issues, and suggestions for improvement."
    )
    
    def _run(
        self,
        sql_query: str,
    ) -> str:
        """Use the tool."""

        llm = get_llm_instance(
            model_name="gpt-4o-mini",
        )
        response = llm.invoke(
            "You are a SQL Evaluation Agent. Your job is to strictly enforce two rules for the generated SQL query:\n"
            "1. The query must NOT perform any CRUD operation (CREATE, INSERT, UPDATE, DELETE, DROP, ALTER, etc). Only SELECT queries are allowed. If the query is a CRUD operation, immediately reject it and explain that only SELECT queries are permitted.\n"
            "2. All values in the WHERE clause must be lowercased using the LOWER() function or by converting the value to lowercase, since all data in the database is stored in lowercase. If the query does not lowercase WHERE clause values, update the query to do so and provide the corrected query.\n"
            f"Here is the SQL query to evaluate:\n{sql_query}\n"
            "Return ONLY the evaluation report, which should include:\n"
            "- A clear statement of whether the query is valid or not.\n"
            "- If the query is invalid, explain why it is invalid and provide suggestions for correction.\n"
            "- If the query is valid, confirm that it is a SELECT query and that all WHERE clause values are lowercased.\n"
            "IMPORTANT: Do NOT return the SQL query itself, only the evaluation report.\n"
            "Ensure your evaluation is concise and focused on correctness and performance issues.\n"
        )

        return response.content

    async def _arun(self, sql_query: str):
        """Use the tool asynchronously."""
        return self._run(sql_query)