# data_transformation_server.py
from typing import Dict, Any, List, Optional
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
import pandas as pd
import json
import ast
import chardet

load_dotenv()

mcp = FastMCP("Data Transformation")

# Root directory for resolving file paths (consistent with file_ops_server)
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
STATIC_ROOT = BASE_DIR / "static"


def _resolve_file_path(file_path: str) -> Path:
    """Resolve a file path relative to the static root directory.
    Strips LLM-generated prefixes like 'sandbox:' and 'file://'."""
    for prefix in ("sandbox:", "file://"):
        if file_path.startswith(prefix):
            file_path = file_path[len(prefix):]
    file_path = file_path.strip()
    
    # Strip "static/" or "static\" prefix if present since we're already
    # resolving relative to STATIC_ROOT (avoids double "static" in path)
    for prefix in ("static/", "static\\"):
        if file_path.lower().startswith(prefix):
            file_path = file_path[len(prefix):]
            break
    
    path = Path(file_path)
    if path.is_absolute():
        try:
            path.relative_to(STATIC_ROOT)
            return path.resolve()
        except ValueError:
            return (STATIC_ROOT / path.name).resolve()
    return (STATIC_ROOT / path).resolve()


def _load_data_from_file(file_path: str) -> List[Dict[str, Any]]:
    """Load data from a CSV or Excel file and return as list of dicts."""
    path = _resolve_file_path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    suffix = path.suffix.lower()
    if suffix == ".csv":
        with open(path, 'rb') as f:
            detected = chardet.detect(f.read(100000))
            encoding = detected.get('encoding', 'utf-8')
        df = pd.read_csv(path, encoding=encoding)
    elif suffix in (".xlsx", ".xls"):
        df = pd.read_excel(path, sheet_name=0)
    elif suffix == ".json":
        with open(path, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        if isinstance(raw, list):
            return raw
        elif isinstance(raw, dict):
            return [raw]
        raise ValueError("JSON file must contain a list or dict")
    else:
        raise ValueError(f"Unsupported file format: {suffix}")
    return df.to_dict('records')


def ensure_list_of_dicts(data: Any) -> List[Dict[str, Any]]:
    """Convert various data formats to list of dictionaries."""
    if isinstance(data, str):
        try:
            data = ast.literal_eval(data)
        except Exception:
            try:
                data = json.loads(data)
            except Exception:
                raise ValueError("Could not parse data string")
    
    if isinstance(data, list):
        if not data:
            return []
        if isinstance(data[0], dict):
            return data
        else:
            raise ValueError("List must contain dictionaries")
    elif isinstance(data, dict):
        return [data]
    elif isinstance(data, pd.DataFrame):
        return data.to_dict('records')
    else:
        raise ValueError(f"Unsupported data type: {type(data)}")


def _get_data(data: Any = None, file_path: str = None) -> List[Dict[str, Any]]:
    """Resolve data from either a direct data argument or a file path.
    At least one of data or file_path must be provided."""
    if data is not None:
        return ensure_list_of_dicts(data)
    if file_path:
        return _load_data_from_file(file_path)
    raise ValueError(
        "Either 'data' (list of dicts) or 'file_path' (path to a CSV/Excel/JSON file "
        "in the static folder) must be provided."
    )

@mcp.tool()
async def filter_data(
    filter_condition: Dict[str, Any],
    data: Optional[List[Dict[str, Any]]] = None,
    file_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Filter data based on conditions.

    Provide data via EITHER 'data' (list of dicts) OR 'file_path' (path to a
    CSV/Excel/JSON file in the static folder). At least one must be provided.

    Args:
        filter_condition (Dict): Filter conditions with format:
            {
                "field": "column_name",
                "operator": "==", "!=", ">", "<", ">=", "<=", "in", "contains",
                "value": value_to_compare
            }
        data (List[Dict], optional): List of dictionaries to filter.
        file_path (str, optional): Path to a data file in the static folder.
    
    Returns:
        dict: Filtered data
    """
    try:
        data_list = _get_data(data, file_path)
        
        if not data_list:
            return {
                "success": True,
                "data": [],
                "original_count": 0,
                "filtered_count": 0
            }
        
        # Simple single condition filtering
        if "field" in filter_condition and "operator" in filter_condition:
            field = filter_condition["field"]
            operator = filter_condition["operator"]
            value = filter_condition.get("value")
            
            filtered = []
            for item in data_list:
                if field not in item:
                    continue
                
                item_value = item[field]
                match = False
                
                if operator == "==":
                    match = item_value == value
                elif operator == "!=":
                    match = item_value != value
                elif operator == ">":
                    match = item_value > value
                elif operator == "<":
                    match = item_value < value
                elif operator == ">=":
                    match = item_value >= value
                elif operator == "<=":
                    match = item_value <= value
                elif operator == "in":
                    match = item_value in value if isinstance(value, list) else False
                elif operator == "contains":
                    match = str(value) in str(item_value)
                
                if match:
                    filtered.append(item)
            
            return {
                "success": True,
                "data": filtered,
                "original_count": len(data_list),
                "filtered_count": len(filtered)
            }
        else:
            return {
                "success": False,
                "error": "Invalid filter condition format. Expected 'field', 'operator', and 'value'"
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def sort_data(
    sort_by: str,
    ascending: bool = True,
    data: Optional[List[Dict[str, Any]]] = None,
    file_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Sort data by a column.

    Provide data via EITHER 'data' (list of dicts) OR 'file_path' (path to a
    CSV/Excel/JSON file in the static folder). At least one must be provided.

    Args:
        sort_by (str): Column name to sort by.
        ascending (bool): Sort order (default: True).
        data (List[Dict], optional): List of dictionaries to sort.
        file_path (str, optional): Path to a data file in the static folder.

    Returns:
        dict: Sorted data
    """
    try:
        data_list = _get_data(data, file_path)
        
        if not data_list:
            return {
                "success": True,
                "data": []
            }
        
        # Check if sort column exists
        if sort_by not in data_list[0]:
            return {
                "success": False,
                "error": f"Column '{sort_by}' not found in data"
            }
        
        # Sort the data
        sorted_data = sorted(
            data_list,
            key=lambda x: x.get(sort_by, ""),
            reverse=not ascending
        )
        
        return {
            "success": True,
            "data": sorted_data,
            "sorted_by": sort_by,
            "ascending": ascending
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def merge_datasets(
    datasets: List[List[Dict[str, Any]]],
    common_column: str
) -> Dict[str, Any]:
    """
    Merge multiple datasets based on a common column.
    
    Args:
        datasets (List[List[Dict]]): List of datasets to merge
        common_column (str): Column name to use for matching rows
    
    Returns:
        dict: Merged dataset
    """
    try:
        if not datasets:
            return {
                "success": False,
                "error": "No datasets provided"
            }
        
        # Convert all datasets to list of dicts
        processed_datasets = []
        for dataset in datasets:
            processed_datasets.append(ensure_list_of_dicts(dataset))
        
        # Merge datasets
        merged_dict = {}
        
        for dataset in processed_datasets:
            for item in dataset:
                if common_column not in item:
                    continue
                
                key = str(item[common_column])
                
                if key not in merged_dict:
                    merged_dict[key] = item.copy()
                else:
                    # Update with new fields (without overwriting existing ones)
                    for field, value in item.items():
                        if field != common_column and field not in merged_dict[key]:
                            merged_dict[key][field] = value
        
        merged_list = list(merged_dict.values())
        
        return {
            "success": True,
            "data": merged_list,
            "row_count": len(merged_list),
            "datasets_merged": len(datasets)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def group_by(
    group_column: str,
    aggregate: Optional[Dict[str, str]] = None,
    data: Optional[List[Dict[str, Any]]] = None,
    file_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Group data by a column and optionally aggregate other columns.

    Provide data via EITHER 'data' (list of dicts) OR 'file_path' (path to a
    CSV/Excel/JSON file in the static folder). At least one must be provided.

    Args:
        group_column (str): Column to group by.
        aggregate (Dict, optional): Dictionary mapping column names to aggregation functions:
            {"column_name": "sum", "count", "mean", "max", "min"}.
        data (List[Dict], optional): List of dictionaries to group.
        file_path (str, optional): Path to a data file in the static folder.

    Returns:
        dict: Grouped and aggregated data
    """
    try:
        data_list = _get_data(data, file_path)
        
        if not data_list:
            return {
                "success": True,
                "data": []
            }
        
        if group_column not in data_list[0]:
            return {
                "success": False,
                "error": f"Column '{group_column}' not found in data"
            }
        
        # Convert to DataFrame for easier grouping
        df = pd.DataFrame(data_list)
        
        if aggregate:
            # Group and aggregate
            grouped = df.groupby(group_column)
            agg_dict = {}
            for col, func in aggregate.items():
                if col in df.columns:
                    if func == "sum":
                        agg_dict[col] = "sum"
                    elif func == "count":
                        agg_dict[col] = "count"
                    elif func == "mean":
                        agg_dict[col] = "mean"
                    elif func == "max":
                        agg_dict[col] = "max"
                    elif func == "min":
                        agg_dict[col] = "min"
            
            if agg_dict:
                result_df = grouped.agg(agg_dict).reset_index()
            else:
                result_df = grouped.size().reset_index(name='count')
        else:
            # Just group and count
            result_df = df.groupby(group_column).size().reset_index(name='count')
        
        result = result_df.to_dict('records')
        
        return {
            "success": True,
            "data": result,
            "grouped_by": group_column
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def select_columns(
    columns: List[str],
    data: Optional[List[Dict[str, Any]]] = None,
    file_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Select specific columns from data.

    Provide data via EITHER 'data' (list of dicts) OR 'file_path' (path to a
    CSV/Excel/JSON file in the static folder). At least one must be provided.

    Args:
        columns (List[str]): List of column/key names to keep.
        data (List[Dict], optional): List of dictionaries (records) to select columns from.
        file_path (str, optional): Path to a data file in the static folder.

    Returns:
        dict: Data with only selected columns
    """
    try:
        data_list = _get_data(data, file_path)
        
        if not data_list:
            return {
                "success": True,
                "data": []
            }
        
        # Check if all columns exist
        missing_columns = [col for col in columns if col not in data_list[0]]
        if missing_columns:
            return {
                "success": False,
                "error": f"Columns not found: {missing_columns}"
            }
        
        # Select columns
        selected_data = []
        for item in data_list:
            selected_item = {col: item.get(col) for col in columns}
            selected_data.append(selected_item)
        
        return {
            "success": True,
            "data": selected_data,
            "selected_columns": columns
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def rename_columns(
    column_mapping: Dict[str, str],
    data: Optional[List[Dict[str, Any]]] = None,
    file_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Rename columns in data.

    Provide data via EITHER 'data' (list of dicts) OR 'file_path' (path to a
    CSV/Excel/JSON file in the static folder). At least one must be provided.

    Args:
        column_mapping (Dict): Dictionary mapping old column names to new names.
        data (List[Dict], optional): List of dictionaries.
        file_path (str, optional): Path to a data file in the static folder.

    Returns:
        dict: Data with renamed columns
    """
    try:
        data_list = _get_data(data, file_path)
        
        if not data_list:
            return {
                "success": True,
                "data": []
            }
        
        # Check if all old columns exist
        missing_columns = [col for col in column_mapping.keys() if col not in data_list[0]]
        if missing_columns:
            return {
                "success": False,
                "error": f"Columns not found: {missing_columns}"
            }
        
        # Rename columns
        renamed_data = []
        for item in data_list:
            renamed_item = {}
            for key, value in item.items():
                new_key = column_mapping.get(key, key)
                renamed_item[new_key] = value
            renamed_data.append(renamed_item)
        
        return {
            "success": True,
            "data": renamed_data,
            "column_mapping": column_mapping
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def convert_format(
    data: Any,
    from_format: str,
    to_format: str
) -> Dict[str, Any]:
    """
    Convert data between different formats (CSV, JSON, Excel).
    
    Args:
        data: Data to convert (can be list of dicts, JSON string, or file path)
        from_format (str): Source format ("json", "csv", "excel", "list")
        to_format (str): Target format ("json", "csv", "excel", "list")
    
    Returns:
        dict: Converted data
    """
    try:
        # Parse input data based on from_format
        if from_format.lower() == "json":
            if isinstance(data, str):
                parsed_data = json.loads(data)
            else:
                parsed_data = data
        elif from_format.lower() == "csv":
            if isinstance(data, str):
                # Assume it's a file path
                df = pd.read_csv(data)
                parsed_data = df.to_dict('records')
            else:
                parsed_data = data
        elif from_format.lower() == "excel":
            if isinstance(data, str):
                # Assume it's a file path
                df = pd.read_excel(data)
                parsed_data = df.to_dict('records')
            else:
                parsed_data = data
        elif from_format.lower() == "list":
            parsed_data = ensure_list_of_dicts(data)
        else:
            return {
                "success": False,
                "error": f"Unsupported from_format: {from_format}"
            }
        
        # Convert to target format
        if to_format.lower() == "json":
            result = json.dumps(parsed_data, indent=2, ensure_ascii=False)
        elif to_format.lower() == "csv":
            df = pd.DataFrame(parsed_data)
            result = df.to_csv(index=False)
        elif to_format.lower() == "excel":
            # For Excel, we return a note that file writing is needed
            result = f"Excel conversion requires file path. Use write_excel tool from file_ops MCP."
        elif to_format.lower() == "list":
            result = ensure_list_of_dicts(parsed_data)
        else:
            return {
                "success": False,
                "error": f"Unsupported to_format: {to_format}"
            }
        
        return {
            "success": True,
            "data": result,
            "from_format": from_format,
            "to_format": to_format
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

if __name__ == "__main__":
    mcp.run(transport="stdio")
