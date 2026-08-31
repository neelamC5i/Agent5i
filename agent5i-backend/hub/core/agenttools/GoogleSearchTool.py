"""
Google Search Tool using Serper API.
"""

import os
import json
import requests
from typing import Optional, Dict, Any
from langchain_core.tools import BaseTool
from retry import retry
from langchain_community.utilities import GoogleSerperAPIWrapper

os.environ["SERPER_API_KEY"] = os.getenv("SERPER_API_KEY")

class GoogleSearchTool(BaseTool):
    """Tool that queries the Serper.dev Google search API."""

    name: str = "google_serper"
    description: str = (
        "A low-cost Google Search API."
        "Useful for when you need to answer questions about current events."
        "Input should be a search query." \
        "The name of the input variable should be 'query'."
    )
    
    def _run(
        self,
        query: str,
    ) -> str:
        """Use the tool."""
        search = GoogleSerperAPIWrapper()
        return str(search.run(query))

    async def _arun(self, query: str):
        """Use the tool asynchronously."""
        return self._run(query)