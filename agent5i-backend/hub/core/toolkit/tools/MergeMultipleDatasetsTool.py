def MergeMultipleDatasetsTool(metadata={}):
    """
    This method is used to merge multiple lists of dictionaries based on a common column value,
    without repeating columns in the output.
    
    Args:
        metadata: dict containing:
            datasets: List of datasets (each dataset is a list of dictionaries)
            common_column: Column name to use for matching rows (default: 'company_name')
    
    Returns:
        Dictionary containing:
            success: Boolean indicating if operation was successful
            message: String representation of merged list of dictionaries
            metainfo: Dictionary containing token and cost information
    """
    datasets = metadata.get('datasets', [])
    common_column = metadata.get('common_column', 'company_name')
    
    # Convert string representation of lists to actual lists if needed
    if isinstance(datasets, str):
        try:
            import ast
            datasets = ast.literal_eval(datasets)
        except:
            return {
                "success": False,
                "message": "Invalid format for datasets. Expected list of lists of dictionaries.",
                "metainfo": {}
            }
    
    # Validate inputs
    if not datasets:
        return {
            "success": False,
            "message": "datasets must be provided and non-empty.",
            "metainfo": {}
        }
    
    # Check if all datasets are lists
    for i, dataset in enumerate(datasets):
        if not isinstance(dataset, list):
            return {
                "success": False,
                "message": f"Dataset at index {i} is not a list.",
                "metainfo": {}
            }
    
    # Create a dictionary to store merged data, keyed by the common column value
    merged_dict = {}
    
    # Process each dataset
    for dataset in datasets:
        for item in dataset:
            if common_column not in item:
                continue  # Skip items that don't have the common column
            
            key = str(item[common_column])
            
            if key not in merged_dict:
                # First time seeing this key, initialize with this item
                merged_dict[key] = item.copy()
            else:
                # Key exists, update with new fields (without overwriting existing ones)
                for field, value in item.items():
                    if field != common_column and field not in merged_dict[key]:
                        merged_dict[key][field] = value
    
    # Convert the dictionary back to a list
    merged_list = list(merged_dict.values())
    
    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }
    
    return {
        "success": True,
        "message": str(merged_list),
        "metainfo": meta_info
    }
