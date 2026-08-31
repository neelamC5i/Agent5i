import ast

def ConcatenateSourcesTool(metadata={}):
    """
    This function is used to concatenate the data from multiple sources.
    """

    final_list = []

    sources = metadata.get("sources", [])

    try:
        # Parse sources_str to get the outer list of lists
        sources = ast.literal_eval(sources)
        
        final_list = []
        
        for source in sources:
            if isinstance(source, list):
                for item in source:
                    final_list.append(item)  

    except (ValueError, SyntaxError):
        print("Invalid sources format. Unable to parse sources_str as a list of lists.")

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
        "success": True,
        "message": str(final_list),
        "metainfo": meta_info
    }