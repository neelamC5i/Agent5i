import ast
import json
import os
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text

_NULL_LIKE = {'none', 'nan', 'null', ''}


def _normalize_date(val):
    """
    Normalize date string values for consistent comparison.
    
    Handles:
    - None/null-like values -> 'nan'
    - Dict-like strings (both Python {'Year': ...} and JSON {"Year": ...} formats)
      -> normalized to consistent JSON format for comparison
    - Other strings -> passed through as-is
    """
    if val is None:
        return 'nan'
    
    s = str(val).strip()
    
    # Handle null-like values
    if s.lower() in _NULL_LIKE:
        return 'nan'
    
    # Normalize dict-like strings to consistent JSON format
    # This handles the mismatch between {'Year': ...} and {"Year": ...}
    if '{' in s:
        try:
            # Try JSON first (double quotes)
            parsed = json.loads(s)
        except json.JSONDecodeError:
            try:
                # Fall back to Python literal eval (single quotes)
                parsed = ast.literal_eval(s)
            except (ValueError, SyntaxError):
                return s
        
        # Re-serialize as JSON for consistent comparison
        if isinstance(parsed, dict):
            return json.dumps(parsed, sort_keys=True)
    
    return s


def _create_engine():
    username = os.environ.get("DB_USER")
    password = os.environ.get("DB_PASSWORD")
    host = os.environ.get("DB_HOST")
    database = os.environ.get("DB_STAGING_NAME")
    port = os.environ.get("DB_PORT")
    if not all([username, password, host, database, port]):
        raise ValueError("PostgreSQL connection requires 'user', 'password', 'host', 'port', and 'database' in the config.")
    return create_engine(f"postgresql+psycopg2://{username}:{quote_plus(password)}@{host}:{port}/{database}")


def fetch_existing_records(table_name, project_code, source_ids):
    """
    Fetch only the records from the DB whose source_id is in the incoming batch.
    Queries against the batch rather than the full table to avoid loading all project rows.
    """
    if not source_ids:
        return set()
    engine = _create_engine()
    with engine.connect() as connection:
        result = connection.execute(
            text(
                f"SELECT source_id, last_update_date FROM {table_name} "
                "WHERE project_code = :project_code AND source_id = ANY(:source_ids)"
            ),
            {"project_code": project_code, "source_ids": list(source_ids)},
        )
        return set(
            (str(row[0]), _normalize_date(row[1]))
            for row in result
        )


def HLSFilterDataTool(metadata={}):
    """
    Filter data by comparing against existing database records.

    Args:
    data (str): String representation of a list of dictionaries containing records to filter
    """
    try:
        data = ast.literal_eval(metadata.get("data"))
        project_code = metadata.get("project_code")
        threshold = int(metadata.get("threshold", 5000))

        if not data:
            return {
                "success": True,
                "message": "[]",
                "metainfo": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0},
            }

        if not project_code:
            raise ValueError("Records must contain project_code")

        source_ids = [str(record.get("ID")) for record in data]
        existing_records = fetch_existing_records("public.agent_hub_response_data", project_code, source_ids)

        filtered_data = [
            record for record in data
            if (str(record.get("ID")), _normalize_date(record.get("Last Update Date"))) not in existing_records
        ]

        if len(filtered_data) > threshold:
            raise ValueError(f"Filtered data exceeds threshold of {threshold} records. Please reduce the number of records.")

        print(f"Total filtered records: {len(filtered_data)}")

        return {
            "success": True,
            "message": str(filtered_data),
            "metainfo": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0},
        }

    except Exception as e:
        return {
            "success": False,
            "message": str(e),
            "metainfo": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "total_cost": 0},
        }
