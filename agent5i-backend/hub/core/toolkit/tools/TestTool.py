def TestTool(metadata):
    """
    A simple test tool to demonstrate dynamic loading and execution.
    
    Args:
        metadata (Dict[str, Any]): Test metadata containing a message
        
    Returns:
        Dict[str, Any]: Response containing success status and echoed message
    """
    message = metadata.get('message', 'No message provided')
    return {
        "success": True,
        "message": f"Test tool executed successfully. Message: {message}",
        "metainfo": {
            "original_message": message
        }
    }
