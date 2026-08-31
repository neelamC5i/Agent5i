import os
import csv
from typing import List, Dict, Any

def ConvertCsvToDictTool(metadata={}) -> List[Dict[str, Any]]:
    """
    Reads a CSV file and converts each row into a dictionary.
    
    Args:
        file_path (str): Path to the CSV file to read
        
    Returns:
        List[Dict[str, Any]]: List of dictionaries where each dictionary represents a row
        
    """

    file_path = metadata.get("path", [])

    if not os.path.exists(file_path):
        raise FileNotFoundError(f"CSV file not found at {file_path}")
        
    result = []
    
    with open(file_path, 'r', newline='') as csvfile:
        # Use DictReader to automatically use first row as headers
        reader = csv.DictReader(csvfile)
        for row in reader:
            result.append(dict(row))
            
    if not result:
        raise ValueError("CSV file is empty")
        
    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
        "success": True,
        "message": str(result),
        "metainfo": meta_info
    }