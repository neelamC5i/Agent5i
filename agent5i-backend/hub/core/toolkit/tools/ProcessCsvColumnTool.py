import pandas as pd
import ast

def ProcessCsvColumnTool(metadata={}):
    """
    This method is used to process a CSV file column and return unique values with optional word removal.
    
    metadata parameters:
    - file_path: Path to the CSV file (string)
    - column_name: Name of the column to process (string)
    - remove_words: (optional) List of words to remove, can be string representation of list or actual list
    """
    file_path = metadata.get('file_path', '')
    column_name = metadata.get('column_name', '')
    
    # Handle remove_words - convert from string if needed
    remove_words = metadata.get('remove_words', [])
    if isinstance(remove_words, str):
        remove_words = ast.literal_eval(remove_words)
    
    # Ensure remove_words is a list of strings
    if not isinstance(remove_words, list):
        remove_words = []
    remove_words = [str(word).strip() for word in remove_words if word]

    # Read the CSV file
    df = pd.read_csv(file_path)
    
    # Get unique values from the column
    unique_values = df[column_name].dropna().unique().tolist()
    
    # If words to remove are specified, process each value
    if remove_words:
        processed_values = []
        for value in unique_values:
            if isinstance(value, (str, int, float)):
                processed_value = str(value)
                # Remove specified words
                for word in remove_words:
                    processed_value = processed_value.replace(str(word), '').strip()
                # Add non-empty processed values
                if processed_value:
                    processed_values.append(processed_value)
        unique_values = sorted(list(set(processed_values)))
    else:
        unique_values = sorted([str(val) for val in unique_values if val])

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
        "success": True,
        "message": str(unique_values),
        "metainfo": meta_info
    }
