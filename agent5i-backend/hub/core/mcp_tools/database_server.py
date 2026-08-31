# database_server.py
from typing import Dict, Any, List, Optional
import os
import sys
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text, inspect, MetaData, Table
from sqlalchemy.exc import SQLAlchemyError
import pandas as pd

load_dotenv()

mcp = FastMCP("Database")

def get_db_connection(db_config: Dict[str, Any]):
    """
    Create a database connection using SQLAlchemy based on the provided config.
    
    Args:
        db_config: Dictionary containing database connection parameters:
            - db_type: 'postgresql', 'mysql', or 'sqlite'
            - host: Database host (optional for sqlite)
            - port: Database port (optional for sqlite)
            - username: Database username (optional for sqlite)
            - password: Database password (optional for sqlite)
            - database: Database name (or file path for sqlite)
            - connection_string: Optional direct connection string
    
    Returns:
        SQLAlchemy engine
    """
    try:
        if "connection_string" in db_config:
            return create_engine(db_config["connection_string"])
        
        db_type = db_config.get("db_type", "postgresql").lower()
        
        if db_type == "sqlite":
            database = db_config.get("database", ":memory:")
            return create_engine(f"sqlite:///{database}")
        
        username = db_config.get("username", "")
        password = db_config.get("password", "")
        host = db_config.get("host", "localhost")
        port = db_config.get("port", "5432" if db_type == "postgresql" else "3306")
        database = db_config.get("database", "")
        
        if not all([username, password, host, database]):
            raise ValueError(f"{db_type} connection requires 'username', 'password', 'host', and 'database'")
        
        encoded_password = quote_plus(password)
        
        if db_type == "postgresql":
            connection_string = f"postgresql+psycopg2://{username}:{encoded_password}@{host}:{port}/{database}"
        elif db_type == "mysql":
            connection_string = f"mysql+mysqldb://{username}:{encoded_password}@{host}:{port}/{database}"
        else:
            raise ValueError(f"Unsupported database type: {db_type}")
        
        return create_engine(connection_string)
    except Exception as e:
        raise Exception(f"Database connection failed: {str(e)}")

@mcp.tool()
async def execute_query(
    query: str,
    db_config: Dict[str, Any],
    params: Optional[List] = None
) -> Dict[str, Any]:
    """
    Execute a custom SQL query on a database.
    
    Args:
        query (str): SQL query to execute
        db_config (Dict): Database configuration with db_type, host, port, username, password, database
        params (List, optional): Parameters for parameterized queries
    
    Returns:
        dict: Query results or error message
    """
    try:
        engine = get_db_connection(db_config)
        
        with engine.connect() as connection:
            if params:
                result = connection.execute(text(query), params)
            else:
                result = connection.execute(text(query))
            
            # Check if it's a SELECT query
            if query.strip().upper().startswith('SELECT'):
                rows = result.fetchall()
                columns = result.keys()
                
                # Convert to list of dictionaries
                results = []
                for row in rows:
                    row_dict = {}
                    for i, col in enumerate(columns):
                        value = row[i]
                        # Convert non-serializable types to strings
                        if value is None:
                            row_dict[col] = None
                        elif isinstance(value, (int, float, str, bool)):
                            row_dict[col] = value
                        else:
                            row_dict[col] = str(value)
                    results.append(row_dict)
                
                if not results:
                    return {
                        "success": True,
                        "message": "No results found",
                        "data": []
                    }
                return {
                    "success": True,
                    "data": results,
                    "row_count": len(results)
                }
            else:
                # For INSERT, UPDATE, DELETE queries
                connection.commit()
                return {
                    "success": True,
                    "message": f"Query executed successfully. {result.rowcount} rows affected.",
                    "rows_affected": result.rowcount
                }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def list_tables(
    db_config: Dict[str, Any],
    schema: Optional[str] = None
) -> Dict[str, Any]:
    """
    List all tables in a database.
    
    Args:
        db_config (Dict): Database configuration
        schema (str, optional): Schema name (for PostgreSQL)
    
    Returns:
        dict: List of table names
    """
    try:
        engine = get_db_connection(db_config)
        inspector = inspect(engine)
        
        if schema:
            tables = inspector.get_table_names(schema=schema)
        else:
            tables = inspector.get_table_names()
        
        if not tables:
            return {
                "success": True,
                "message": "No tables found",
                "tables": []
            }
        
        return {
            "success": True,
            "tables": tables,
            "count": len(tables)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def get_table_schema(
    db_config: Dict[str, Any],
    table_name: str,
    schema: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get schema information for a table.
    
    Args:
        db_config (Dict): Database configuration
        table_name (str): Name of the table
        schema (str, optional): Schema name (for PostgreSQL)
    
    Returns:
        dict: Table schema information including columns, types, and constraints
    """
    try:
        engine = get_db_connection(db_config)
        inspector = inspect(engine)
        
        columns = inspector.get_columns(table_name, schema=schema)
        primary_keys = inspector.get_primary_keys(table_name, schema=schema)
        foreign_keys = inspector.get_foreign_keys(table_name, schema=schema)
        indexes = inspector.get_indexes(table_name, schema=schema)
        
        column_info = []
        for col in columns:
            column_info.append({
                "name": col["name"],
                "type": str(col["type"]),
                "nullable": col.get("nullable", True),
                "default": str(col.get("default", "")) if col.get("default") is not None else None
            })
        
        return {
            "success": True,
            "table_name": table_name,
            "schema": schema,
            "columns": column_info,
            "primary_keys": primary_keys,
            "foreign_keys": foreign_keys,
            "indexes": [{"name": idx["name"], "columns": idx["column_names"]} for idx in indexes]
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def insert_data(
    db_config: Dict[str, Any],
    table_name: str,
    data: List[Dict[str, Any]],
    schema: Optional[str] = None
) -> Dict[str, Any]:
    """
    Insert data into a table.
    
    Args:
        db_config (Dict): Database configuration
        table_name (str): Name of the table
        data (List[Dict]): List of dictionaries, each representing a row to insert
        schema (str, optional): Schema name (for PostgreSQL)
    
    Returns:
        dict: Result of the insert operation
    """
    try:
        engine = get_db_connection(db_config)
        
        if not data:
            return {
                "success": False,
                "error": "No data provided to insert"
            }
        
        # Convert to DataFrame for easier handling
        df = pd.DataFrame(data)
        
        # Insert data
        with engine.connect() as connection:
            if schema:
                full_table_name = f"{schema}.{table_name}"
            else:
                full_table_name = table_name
            
            df.to_sql(
                table_name,
                connection,
                schema=schema,
                if_exists="append",
                index=False
            )
            connection.commit()
        
        return {
            "success": True,
            "message": f"Successfully inserted {len(data)} rows into {table_name}",
            "rows_inserted": len(data)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def update_data(
    db_config: Dict[str, Any],
    table_name: str,
    data: Dict[str, Any],
    where_clause: str,
    schema: Optional[str] = None
) -> Dict[str, Any]:
    """
    Update records in a table.
    
    Args:
        db_config (Dict): Database configuration
        table_name (str): Name of the table
        data (Dict): Dictionary of column:value pairs to update
        where_clause (str): WHERE clause for the update (e.g., "id = 1")
        schema (str, optional): Schema name (for PostgreSQL)
    
    Returns:
        dict: Result of the update operation
    """
    try:
        engine = get_db_connection(db_config)
        
        if not data:
            return {
                "success": False,
                "error": "No data provided to update"
            }
        
        # Build SET clause
        set_clauses = []
        values = {}
        for key, value in data.items():
            set_clauses.append(f"{key} = :{key}")
            values[key] = value
        
        if schema:
            full_table_name = f"{schema}.{table_name}"
        else:
            full_table_name = table_name
        
        query = f"UPDATE {full_table_name} SET {', '.join(set_clauses)} WHERE {where_clause}"
        
        with engine.connect() as connection:
            result = connection.execute(text(query), values)
            connection.commit()
            
            return {
                "success": True,
                "message": f"Successfully updated {result.rowcount} rows in {table_name}",
                "rows_affected": result.rowcount
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def delete_data(
    db_config: Dict[str, Any],
    table_name: str,
    where_clause: str,
    schema: Optional[str] = None
) -> Dict[str, Any]:
    """
    Delete records from a table.
    
    Args:
        db_config (Dict): Database configuration
        table_name (str): Name of the table
        where_clause (str): WHERE clause for the delete (e.g., "id = 1")
        schema (str, optional): Schema name (for PostgreSQL)
    
    Returns:
        dict: Result of the delete operation
    """
    try:
        engine = get_db_connection(db_config)
        
        if schema:
            full_table_name = f"{schema}.{table_name}"
        else:
            full_table_name = table_name
        
        query = f"DELETE FROM {full_table_name} WHERE {where_clause}"
        
        with engine.connect() as connection:
            result = connection.execute(text(query))
            connection.commit()
            
            return {
                "success": True,
                "message": f"Successfully deleted {result.rowcount} rows from {table_name}",
                "rows_affected": result.rowcount
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

if __name__ == "__main__":
    mcp.run(transport="stdio")
