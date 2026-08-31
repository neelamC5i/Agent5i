import os
from urllib.parse import urlparse

from dotenv import load_dotenv
from langchain_core.tools import BaseTool
from firecrawl import Firecrawl


load_dotenv()

FIRECRAWL_API_KEY = os.getenv('FIRECRAWL_API_KEY')


class FireCrawlTool(BaseTool):
    name: str = "FireCrawl"
    description: str = """
    A tool for scraping a single web page and extracting its content as Markdown
    using the FireCrawl API. It strips boilerplate (nav, footer, ads) and returns
    only the main content of the page in clean Markdown format.
    input: A single URL string to scrape, with optional flags for content filtering and cache age.
    output: A dictionary containing the URL as key and the extracted Markdown content as value,
            or an error message string if the scrape fails.
    """

    def _normalize_url(self, url: str) -> str:
        """Normalize a URL by adding https:// scheme if missing."""
        url = url.strip()
        if not url:
            return url
        parsed = urlparse(url)
        if not parsed.scheme:
            url = "https://" + url
        return url

    def _run(self, url: str, only_main_content: bool = True, max_age: int = 172800000) -> dict | str:
        """
        Scrape a single URL and return its content as Markdown.

        Args:
            url: The web page URL to scrape (scheme is added automatically if missing).
            only_main_content: If True, strip navigation, headers, footers, and ads,
                               returning only the primary page content. Defaults to True.
            max_age: Maximum cache age in milliseconds. Pages cached within this window
                     are returned from cache instead of re-fetched. Defaults to 172800000 (48 hours).

        Returns:
            dict: A dictionary with the URL as key and the Markdown content as value,
                  e.g. {"https://example.com": "# Page Title\n\nBody text..."}.
            str:  An error message string if the scrape fails.
        """
        try:
            url = self._normalize_url(url)
            if not url:
                return "Error: empty URL provided."

            app = Firecrawl(api_key=FIRECRAWL_API_KEY)

            data = app.scrape(
                url,
                only_main_content=only_main_content,
                max_age=max_age,
                formats=["markdown"],
            )

            markdown = data.get("markdown", "") if isinstance(data, dict) else str(data)
            return {url: markdown}
        except Exception as e:
            return f"Error scraping {url}: {e}"