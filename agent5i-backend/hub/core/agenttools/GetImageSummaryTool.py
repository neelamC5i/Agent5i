"""
Google Search Tool using Serper API.
"""

from langchain_core.tools import BaseTool
import os
import google.genai as genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=api_key)
subscription_key = os.getenv("BING_SEARCH_API_KEY")

class GetImageSummaryTool(BaseTool):
    """Get image summary using Google Generative AI."""

    name: str = "get_image_summary"
    description: str = (
        "Get image summary using Google Generative AI. "
        "Input: URL of the image. "
        "Output: Summary of the image."
    )
    
    def _run(
        self,
        url: str,
        prompt: str,
    ) -> str:
        """Use the tool."""
        file1 = genai.upload_file(path=url)
        file1 = genai.get_file(file1.name)

        model = genai.GenerativeModel(model_name="models/gemini-1.5-flash")

        response = model.generate_content([prompt, file1], request_options={"timeout": 600})
        genai.delete_file(file1.name)
    
        return response.text


    async def _arun(self, url: str, prompt: str):
        """Use the tool asynchronously."""
        return self._run(url, prompt)