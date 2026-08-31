def MergeSourcesTool(metadata={}):
    """
    This method is used to merge two lists of dictionaries based on a common column value.
    Args:
        metadata: dict containing:
            source1: First list of dictionaries
            source2: Second list of dictionaries
            common_column: Column name to use for matching rows
    Returns:
        Dictionary containing:
            success: Boolean indicating if operation was successful
            message: String representation of merged list of dictionaries
            metainfo: Dictionary containing token and cost information
    """
    source1 = metadata.get('source1', [])
    source2 = metadata.get('source2', [])
    common_column = metadata.get('common_column', '')

    # Convert string representation of lists to actual lists if needed
    if isinstance(source1, str):
        try:
            import ast
            source1 = ast.literal_eval(source1)
        except:
            return {
                "success": False,
                "message": "Invalid format for source1. Expected list of dictionaries.",
                "metainfo": {}
            }

    if isinstance(source2, str):
        try:
            import ast
            source2 = ast.literal_eval(source2)
        except:
            return {
                "success": False,
                "message": "Invalid format for source2. Expected list of dictionaries.",
                "metainfo": {}
            }

    # Validate inputs
    if not source1 or not source2:
        return {
            "success": False,
            "message": "Both source1 and source2 must be provided and non-empty.",
            "metainfo": {}
        }

    if not common_column:
        return {
            "success": False,
            "message": "common_column must be provided.",
            "metainfo": {}
        }

    # Create dictionaries for faster lookup
    source2_dict = {str(item[common_column]): item for item in source2}
    
    # Check if there are any matches
    has_matches = False
    for item1 in source1:
        key = str(item1[common_column])
        if key in source2_dict:
            has_matches = True
            break
    
    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    # If no matches found, return source1 as is
    if not has_matches:
        return {
            "success": True,
            "message": str(source1),
            "metainfo": meta_info
        }
    
    # If matches exist, merge the sources
    merged_list = []
    for item1 in source1:
        key = str(item1[common_column])
        if key in source2_dict:
            # Merge the two dictionaries, with source2 values taking precedence for duplicate keys
            merged_item = {**item1, **source2_dict[key]}
            merged_list.append(merged_item)
        else:
            merged_list.append(item1)

    return {
        "success": True,
        "message": str(merged_list),
        "metainfo": meta_info
    }
