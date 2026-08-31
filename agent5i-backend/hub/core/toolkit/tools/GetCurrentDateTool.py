from datetime import datetime
from langchain_core.tools import BaseTool
from typing import Any

class GetCurrentDateTool(BaseTool):
    """A tool for getting the current date"""
    
    name: str = "GetCurrentDateTool"
    description: str = "Returns the current date in the format 'YYYY-MM-DD'."
    
    def _run(self, **kwargs) -> dict:
        """
        Returns the current date in the format 'YYYY-MM-DD'.
        
        Returns:
            dict: Dictionary containing success status, formatted date, and metadata
        """
        try:
            current_date = datetime.now()
            formatted_date = current_date.strftime("%Y-%m-%d")

            meta_info = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "total_cost": 0,
            }
            
            return {
                "success": True,
                "message": str(formatted_date),
                "metainfo": meta_info
            }
        
        except Exception as e:
            error_result = {
                "success": False,
                "message": f"Failed to get current date: {str(e)}",
                "metainfo": {"error": str(e)}
            }
            return error_result
    
    async def _arun(self, **kwargs) -> dict:
        """Async version of the tool"""
        return self._run(**kwargs)