"""
Google Search Tool using Serper API.
"""

import os
from langchain_core.tools import BaseTool
from retry import retry
from langchain_community.utilities import GoogleSerperAPIWrapper

os.environ["SERPER_API_KEY"] = os.getenv("SERPER_API_KEY")

class GoogleSearchWithSourcesTool(BaseTool):
    """Tool that queries the Serper.dev Google search API."""

    name: str = "google_serper_with_sources"
    description: str = (
        "A tool using the Serper API to search Google. "
        "Useful for when you need to find information from the web. "
        "Input should be a search query. "
        "The output is a JSON object with the search results and Metadata. "
    )
    
    def _run(
        self,
        query: str,
    ) -> str:
        """Use the tool."""
        search = GoogleSerperAPIWrapper(type="news", tbs="qdr:m")
        return str(search.results(query))

    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)