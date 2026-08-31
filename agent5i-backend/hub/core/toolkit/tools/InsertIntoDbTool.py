from sqlalchemy import create_engine, text, MetaData, Table, UniqueConstraint
import pandas as pd
from urllib.parse import quote_plus
import ast
import json
import math
from datetime import date, datetime

import numpy as np
from sqlalchemy.dialects.postgresql import insert


def _sanitize_db_value(value):
    """Normalize cell values for DB drivers when the process locale is ASCII (e.g. Docker)."""
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, np.generic):
        return _sanitize_db_value(value.item())
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        return value.encode("utf-8", errors="replace").decode("utf-8")
    return value


def _sanitize_records(records):
    return [{col: _sanitize_db_value(val) for col, val in row.items()} for row in records]


def _create_db_engine(db_type, username, password, host, port, database):
    encoded_password = quote_plus(password)
    if db_type == "mysql":
        connection_string = (
            f"mysql+pymysql://{username}:{encoded_password}@{host}:{port}/{database}"
            "?charset=utf8mb4"
        )
        connect_args = {"charset": "utf8mb4"}
    else:
        connection_string = (
            f"postgresql+psycopg2://{username}:{encoded_password}@{host}:{port}/{database}"
        )
        connect_args = {
            "sslmode": "require",
            "options": "-c client_encoding=UTF8",
        }
    return create_engine(connection_string, connect_args=connect_args)


def _parse_data_payload(data):
    if isinstance(data, str):
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            try:
                return ast.literal_eval(data)
            except (SyntaxError, ValueError):
                if data.endswith(".csv"):
                    return pd.read_csv(data)
                if data.endswith(".json"):
                    return pd.read_json(data)
                if data.endswith(".xlsx"):
                    return pd.read_excel(data)
                raise ValueError(f"Could not parse data string: {data[:200]}")
    return data


def _unique_key_column_sets(table):
    """Return column-name tuples for the table PK and unique constraints."""
    keys = []
    if table.primary_key and table.primary_key.columns:
        keys.append(tuple(col.name for col in table.primary_key.columns))
    for constraint in table.constraints:
        if isinstance(constraint, UniqueConstraint):
            keys.append(tuple(col.name for col in constraint.columns))
    return keys


def _resolve_on_conflict_columns(table, composite_keys):
    """
    Map user-supplied composite_keys to an actual PK/unique constraint on the table.
    PostgreSQL ON CONFLICT requires columns that match an existing unique index exactly.
    Extra columns in composite_keys (e.g. data_count) are ignored when a subset matches.
    Returns column names in index order, or None if no constraint matches (plain INSERT).
    """
    if not composite_keys:
        return None

    requested = frozenset(composite_keys)
    candidates = _unique_key_column_sets(table)
    if not candidates:
        print(
            f"Warning: no primary/unique key on '{table.name}'; "
            "inserting without ON CONFLICT handling"
        )
        return None

    for cols in candidates:
        if frozenset(cols) == requested:
            return list(cols)

    # User listed superset of a real key (e.g. included data_count in composite_keys)
    subset_matches = [cols for cols in candidates if frozenset(cols).issubset(requested)]
    if subset_matches:
        best = max(subset_matches, key=len)
        dropped = set(composite_keys) - set(best)
        if dropped:
            print(
                f"Warning: composite_keys {composite_keys} do not match a unique constraint; "
                f"using ON CONFLICT on {list(best)} (ignored: {sorted(dropped)})"
            )
        return list(best)

    print(
        f"Warning: composite_keys {composite_keys} do not match any unique constraint on "
        f"'{table.name}' ({[list(c) for c in candidates]}); inserting without ON CONFLICT"
    )
    return None


def InsertIntoDbTool(metadata={}):
    db_type = metadata.get("db_type")
    table_name = metadata.get("table_name")
    data = metadata.get("data")
    composite_keys = ast.literal_eval(metadata.get("composite_keys", "[]"))
    
    if not db_type:
        raise ValueError("db_type is required")
    if not table_name:
        raise ValueError("table_name is required")
    # Allow empty list/df (upstream may have zero rows); only reject missing key / None
    if data is None:
        raise ValueError("data is required")

    # Convert data to DataFrame if needed
    data = _parse_data_payload(data)

    if isinstance(data, pd.DataFrame):
        df = data
    elif isinstance(data, (dict, list)):
        df = pd.DataFrame(data)
    elif not isinstance(data, str):
        raise ValueError(f"Unsupported data type: {type(data)}")
    else:
        raise ValueError(f"Could not parse data string: {data[:200]}")

    if df.empty:
        return {
            "success": True,
            "message": "No rows to insert (empty dataset).",
            "metainfo": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0,
            },
        }

    # Handle column mapping if provided
    column_mapping = metadata.get("column_mapping")
    if column_mapping:
        if isinstance(column_mapping, str):
            try:
                column_mapping = ast.literal_eval(column_mapping)
            except:
                raise ValueError("column_mapping must be a valid dictionary string or dictionary")
        
        mapped_df = pd.DataFrame()
        for source_col, target_info in column_mapping.items():
            # Handle both string mapping and dict mapping with default value
            if isinstance(target_info, str):
                target_col = target_info
                if source_col in df.columns:
                    mapped_df[target_col] = df[source_col]
            elif isinstance(target_info, dict):
                target_col = target_info.get('target')
                default_value = target_info.get('default')
                if source_col in df.columns:
                    mapped_df[target_col] = df[source_col]
                elif default_value is not None:
                    mapped_df[target_col] = default_value
            
        if mapped_df.empty:
            raise ValueError("No mapped columns found in the data")
        df = mapped_df

    if db_type == 'mysql' or db_type == 'postgresql':
        username = metadata.get("username")
        password = metadata.get("password")
        host = metadata.get("host")
        database = metadata.get("database")
        port = metadata.get("port")
        
        if not all([username, password, host, database, port]):
            raise ValueError(f"{db_type} connection requires 'username', 'password', 'host', 'port', and 'database'")
            
        engine = _create_db_engine(db_type, username, password, host, port, database)
        metadata_obj = MetaData()
        metadata_obj.reflect(bind=engine)
        table = Table(table_name, metadata_obj, autoload_with=engine)
        
        # Convert DataFrame to list of dictionaries for bulk insert
        records = _sanitize_records(df.to_dict("records"))
        del df

        with engine.connect() as conn:
            with conn.begin():
                if db_type == "postgresql":
                    conn.execute(text("SET client_encoding TO 'UTF8'"))
                    stmt = insert(table)
                    conflict_columns = _resolve_on_conflict_columns(table, composite_keys)
                    if conflict_columns:
                        stmt = stmt.on_conflict_do_nothing(
                            index_elements=conflict_columns
                        )
                    conn.execute(stmt, records)
                    del records
                elif db_type == "mysql":
                    cols = list(records[0].keys()) if records else []
                    values = [[row[c] for c in cols] for row in records]
                    del records
                    prefix = "INSERT IGNORE INTO" if composite_keys else "INSERT INTO"
                    placeholders = ", ".join(["%s"] * len(cols))
                    conn.execute(
                        text(
                            f"{prefix} {table_name} ({', '.join(cols)}) "
                            f"VALUES ({placeholders})"
                        ),
                        values,
                    )
            print("Bulk insert completed successfully")
            
    elif db_type == 'databricks':
        host = metadata.get("host")
        http_path = metadata.get("http_path")
        access_token = metadata.get("access_token")
        catalog = metadata.get("catalog")
        schema = metadata.get("schema")
        
        if not all([host, http_path, access_token, catalog, schema]):
            raise ValueError("Databricks connection requires 'host', 'http_path', 'access_token', 'catalog', and 'schema'")
            
        encoded_access_token = quote_plus(access_token)
        engine = create_engine(
            f"databricks://token:{encoded_access_token}@{host}?http_path={http_path}&catalog={catalog}&schema={schema}",
            query_cache_size=0
        )
        
        with engine.connect() as connection:
            df.rename(columns=lambda x: x.strip(), inplace=True)
            df.to_sql(table_name, connection, if_exists='append', index=False)
            
    else:
        raise ValueError(f"Unsupported database type: {db_type}. Supported types are: mysql, postgresql, databricks")
        
    return {
        "success": True,
        "message": f"Data insertion to {db_type} database successful!",
        "metainfo": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
        }
    }
