import logging
from typing import Optional, Type, Dict, Any, Literal

from supabase import create_client, Client
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class SupabaseTableInput(BaseModel):
    """Input schema for the Supabase table connector tool"""
    host: str = Field(description="Supabase project URL, e.g. https://xxxxx.supabase.co")
    service_role_key: str = Field(description="Supabase service role secret key")
    table_name: str = Field(description="Name of the Supabase table to operate on")
    operation: Literal["select", "insert", "update", "delete"] = Field(
        description="The operation to perform on the table"
    )
    columns: Optional[str] = Field(
        default="*",
        description="Comma-separated columns to return (used for 'select'). Defaults to all columns.",
    )
    data: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Row data as a key-value dict. Required for 'insert' and 'update'.",
    )
    conditions: Optional[Dict[str, Any]] = Field(
        default=None,
        description=(
            "Optional equality filters as a key-value dict, e.g. {'id': 5, 'status': 'active'}. "
            "Applied to 'select', 'update', and 'delete' operations."
        ),
    )


class SupabaseTableTool(BaseTool):
    """A tool for querying Supabase tables via the supabase-py PostgREST client"""

    name: str = "SupabaseTableTool"
    description: str = (
        "Perform select, insert, update, or delete operations on a Supabase "
        "table via the REST API and return the result as JSON. Provide host "
        "(project URL), service_role_key, table_name, operation, and "
        "optionally columns, data, and conditions."
    )
    args_schema: Type[BaseModel] = SupabaseTableInput

    def _run(
        self,
        host: str,
        service_role_key: str,
        table_name: str,
        operation: str,
        columns: str = "*",
        data: Optional[Dict[str, Any]] = None,
        conditions: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> dict:
        """
        Perform a select/insert/update/delete operation on a Supabase table.

        Args:
            host: Supabase project URL
            service_role_key: Supabase service role secret key
            table_name: Name of the table to operate on
            operation: One of 'select', 'insert', 'update', 'delete'
            columns: Columns to return for 'select' (defaults to '*')
            data: Row data for 'insert'/'update'
            conditions: Optional equality filters for 'select'/'update'/'delete'

        Returns:
            dict: success status and the resulting data as JSON
        """
        try:
            if operation == "insert" and not data:
                return {
                    "success": False,
                    "message": "'data' is required for the 'insert' operation",
                    "metainfo": {"error": "Missing required field: data"},
                }

            if operation == "update" and not data:
                return {
                    "success": False,
                    "message": "'data' is required for the 'update' operation",
                    "metainfo": {"error": "Missing required field: data"},
                }

            supabase: Client = create_client(host, service_role_key)
            table = supabase.table(table_name)

            if operation == "select":
                query = table.select(columns or "*")
                if conditions:
                    for column, value in conditions.items():
                        query = query.eq(column, value)
                response = query.execute()

            elif operation == "insert":
                response = table.insert(data).execute()

            elif operation == "update":
                query = table.update(data)
                if conditions:
                    for column, value in conditions.items():
                        query = query.eq(column, value)
                response = query.execute()

            elif operation == "delete":
                query = table.delete()
                if conditions:
                    for column, value in conditions.items():
                        query = query.eq(column, value)
                response = query.execute()

            else:
                return {
                    "success": False,
                    "message": f"Unsupported operation: {operation}",
                    "metainfo": {"error": f"Unsupported operation: {operation}"},
                }

            result_data = response.data
            row_count = len(result_data) if isinstance(result_data, list) else (1 if result_data else 0)

            logger.info(
                "SupabaseTableTool executed: host=%s table=%s operation=%s row_count=%s",
                host,
                table_name,
                operation,
                row_count,
            )

            result = {
                "success": True,
                "message": str(result_data),
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                    "row_count": row_count,
                    "operation": operation,
                    "table_name": table_name,
                },
            }

            return result

        except Exception as e:
            error_result = {
                "success": False,
                "message": f"Unexpected error: {str(e)}",
                "metainfo": {"error": f"Unexpected error: {str(e)}"},
            }
            return error_result

    async def _arun(
        self,
        host: str,
        service_role_key: str,
        table_name: str,
        operation: str,
        columns: str = "*",
        data: Optional[Dict[str, Any]] = None,
        conditions: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> dict:
        """Async version of the tool"""
        return self._run(
            host, service_role_key, table_name, operation, columns, data, conditions, **kwargs
        )