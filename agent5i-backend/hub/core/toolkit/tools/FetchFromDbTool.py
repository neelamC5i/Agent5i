from sqlalchemy import create_engine, text
from urllib.parse import quote_plus
import pandas as pd
from langchain_core.tools import BaseTool
from typing import Any, Type, Optional
from pydantic import BaseModel, Field


def _cell_to_str(value: Any) -> str:
    """Convert a DB cell to str without assuming ASCII."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


class FetchFromDbInput(BaseModel):
    """Input schema for database fetch tool"""
    db_type: str = Field(description="Database type: mysql or postgresql")
    username: str = Field(description="Database username")
    password: str = Field(description="Database password")
    host: str = Field(description="Database host")
    database: str = Field(description="Database name")
    port: str = Field(description="Database port")
    table_name: Optional[str] = Field(default=None, description="Table name to fetch from")
    query: Optional[str] = Field(default=None, description="Custom SQL query to execute")

class FetchFromDbTool(BaseTool):
    """A tool for fetching data from MySQL or PostgreSQL databases"""
    
    name: str = "FetchFromDbTool"
    description: str = "Fetch data from MySQL or PostgreSQL databases using table name or custom query"
    args_schema: Type[BaseModel] = FetchFromDbInput
    
    def _run(
        self,
        db_type: str,
        username: str,
        password: str,
        host: str,
        database: str,
        port: str,
        table_name: Optional[str] = None,
        query: Optional[str] = None,
        **kwargs
    ) -> dict:
        """
        Fetch data from database
        
        Returns:
            str: JSON string containing success status and data
        """
        try:
            print(f"Fetching data from {db_type} database")
            
            if db_type not in ['mysql', 'postgresql']:
                raise ValueError("Database type must be 'mysql' or 'postgresql'")
            
            # Build connection string
            encoded_password = quote_plus(password)
            
            if db_type == 'mysql':
                if not all([username, password, host, database, port]):
                    raise ValueError("MySQL connection requires 'username', 'password', 'host', 'port', and 'database'")
                connection_string = (
                    f"mysql+pymysql://{username}:{encoded_password}@{host}:{port}/{database}"
                    "?charset=utf8mb4"
                )

            elif db_type == 'postgresql':
                if not all([username, password, host, database, port]):
                    raise ValueError("PostgreSQL connection requires 'username', 'password', 'host', 'port', and 'database'")
                connection_string = f"postgresql+psycopg2://{username}:{encoded_password}@{host}:{port}/{database}"

            connect_args = {}
            if db_type == 'mysql':
                connect_args["ssl"] = {"ssl": True}
                connect_args["charset"] = "utf8mb4"
            elif db_type == 'postgresql':
                # Neon and many managed Postgres providers require TLS.
                connect_args["sslmode"] = "require"
                # Avoid ASCII decode errors when rows contain UTF-8 (e.g. product titles).
                connect_args["options"] = "-c client_encoding=UTF8"

            engine = create_engine(connection_string, connect_args=connect_args)
            with engine.connect() as connection:
                if db_type == "postgresql":
                    connection.execute(text("SET client_encoding TO 'UTF8'"))

                if query:
                    df = pd.read_sql_query(query, connection)
                elif table_name:
                    df = pd.read_sql_query(text(f"SELECT * FROM {table_name}"), connection)
                else:
                    raise ValueError("Either 'table_name' or 'query' must be provided.")
                
                # Convert to list of dictionaries
                data_list = [
                    {col: _cell_to_str(row[col]) for col in df.columns}
                    for _, row in df.iterrows()
                ]
                del df

                print(f"Database connection and data retrieval successful!")
                
                result = {
                    "success": True,
                    "message": str(data_list),
                    "metainfo": {
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "total_tokens": 0,
                        "total_cost": 0,
                    }
                }
                
                return result
        
        except Exception as e:
            error_result = {
                "success": False,
                "message": f"Database fetch error: {str(e)}",
                "metainfo": {"error": str(e)}
            }
            return error_result
    
    async def _arun(
        self,
        db_type: str,
        username: str,
        password: str,
        host: str,
        database: str,
        port: str,
        table_name: Optional[str] = None,
        query: Optional[str] = None,
        **kwargs
    ) -> dict:
        """Async version of the tool"""
        return self._run(db_type, username, password, host, database, port, table_name, query, **kwargs)