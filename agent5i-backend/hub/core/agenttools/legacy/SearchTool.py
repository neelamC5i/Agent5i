"""
Holds all the tools that can crawl or call APIs for data.
"""

from langchain_community.tools import DuckDuckGoSearchRun
from langchain_core.tools import tool, StructuredTool, BaseTool

from retry import retry


class SearchTool(BaseTool):
    name: str = "WebSearch"
    description: str = "Use this tool when you need to search the web for information"
 
    @retry(tries=3, delay=1, backoff=2)
    def _run(self, query: str) -> str:
        try:
            search = DuckDuckGoSearchRun()
            results = search.invoke(query)
        except Exception as e:
            return f"Error searching web: {e}"
        return results
    
    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)