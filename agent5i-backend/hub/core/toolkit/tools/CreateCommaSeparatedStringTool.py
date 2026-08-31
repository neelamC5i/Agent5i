import ast

def CreateCommaSeparatedStringTool(metadata={}):
    """
    This method takes a list of words and creates a comma-separated string.
    
    metadata parameters:
    - words: List of words to join (list or string representation of list)
    """
    
    # Get the words from metadata
    words_input = ast.literal_eval(metadata.get('words', []))

    # Handle string representation of list with quotes and spaces
    if isinstance(words_input, str):
        import re
        # Split by spaces outside quotes
        words_list = re.findall(r'"([^"]*)"|\S+', words_input)
        # Remove leading/trailing spaces and quotes
        words = [word.strip().replace('"', '') for word in words_list if word.strip()]
    elif isinstance(words_input, list):
        words = [str(word).strip().replace('"', '') for word in words_input if word]
    else:
        words = [str(words_input).strip().replace('"', '')]

    # Remove duplicate words and join with commas
    unique_words = sorted(list(set(word for word in words if word)))

    result = [', '.join(str(word).strip() for word in unique_words if word)]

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