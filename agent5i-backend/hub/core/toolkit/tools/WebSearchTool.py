from langchain_community.tools import DuckDuckGoSearchRun

def WebSearchTool(metadata={}) -> str:
    """
    Use this tool when you need to search the web for information.

    Args:
    query (str): The search query.

    Returns:
    str: The search results.
    """
    
    query = metadata["query"]
    search = DuckDuckGoSearchRun()
    results = search.invoke(query)

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
            "success": True,
            "message": results,
            "metainfo": meta_info
        }