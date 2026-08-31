from typing import Dict, Any

import ast

def ColumnMapperTool(metadata: Dict[str, Any]):
    """
    Map columns from different sources to common column names.

    Args:
    metadata (dict): Dictionary containing:
        - data (list): List of dictionaries containing the source data
        - mapping (dict): Dictionary mapping source column names to common column names

    Returns:
    dict: A dictionary containing:
        - message (str): The mapped data as a string
        - metainfo (dict): Metadata about the operation
    """

    data = ast.literal_eval(metadata.get('data', []))
    mapping = ast.literal_eval(metadata.get('mapping', {}))

    mapped_data = []
    for item in data:
        mapped_item = {dest_col: None for dest_col in mapping.values()}
        for src_col, dest_col in mapping.items():
            if src_col in item:
                mapped_item[dest_col] = item[src_col]
        
        # Keep unmapped columns
        for src_col, value in item.items():
            if src_col not in mapping:
                mapped_item[src_col] = value
        
        mapped_data.append(mapped_item)

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
        "success": True,
        "message": str(mapped_data),
        "metainfo": meta_info
    }
