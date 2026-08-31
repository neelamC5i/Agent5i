from typing import Dict, Any, List
import ast

def MultiDataColumnMapperTool(metadata: Dict[str, Any]):
    """
    Map columns from multiple data sources to common column names.

    Args:
    metadata (dict): Dictionary containing:
        - data_sources (list): List of string representations of data lists, where each data list is a list of dictionaries
                             Example: [
                                 '[{"col1": "val1"}, {"col1": "val2"}]',  # First data source as string
                                 '[{"colA": "valA"}, {"colA": "valB"}]'   # Second data source as string
                             ]
        - mappings (list): List of dictionaries mapping source column names to common column names for each data source
                          Example: [
                              {"col1": "common_col"},  # Mapping for first data source
                              {"colA": "common_col"}   # Mapping for second data source
                          ]

    Returns:
    dict: A dictionary containing:
        - success (bool): Whether the operation was successful
        - message (str): The mapped data as a string
        - metainfo (dict): Metadata about the operation
    """
    # Parse outer lists using literal_eval
    data_sources = ast.literal_eval(metadata.get('data_sources', '[]'))
    mappings = ast.literal_eval(metadata.get('mappings', '[]'))

    # Validate input lengths
    if len(data_sources) != len(mappings):
        return {
            "success": False,
            "message": "Error: Number of data sources does not match number of mappings.",
            "metainfo": {}
        }

    mapped_data = []

    # Process each data source with its corresponding mapping
    for data_list_str, mapping in zip(data_sources, mappings):
        # Parse the string representation of the data list
        data_list = ast.literal_eval(str(data_list_str)) if isinstance(data_list_str, str) else data_list_str
        mapping = ast.literal_eval(str(mapping)) if isinstance(mapping, str) else mapping
        
        # Map each item in the data list
        for item in data_list:
            # Initialize mapped item with destination columns set to None
            mapped_item = {dest_col: None for dest_col in mapping.values()}
            
            # Apply mappings
            for src_col, dest_col in mapping.items():
                if src_col in item:
                    mapped_item[dest_col] = item[src_col]
            
            mapped_data.append(mapped_item)
        del data_list  # free each parsed source after processing

    del data_sources  # all input strings no longer needed

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    message = str(mapped_data)
    del mapped_data  # free merged list before returning its string form

    return {
        "success": True,
        "message": message,
        "metainfo": meta_info
    }
