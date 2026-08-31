import logging
import re
from datetime import datetime, timezone
from typing import Optional, Type, List

import feedparser
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class RssFeedScraperInput(BaseModel):
    """Input schema for the RSS feed scraper tool"""
    url: str = Field(description="The RSS feed URL to parse")


class RssFeedItem(BaseModel):
    """Structured schema for a single RSS feed item"""
    title: str
    link: str
    pubDate: str
    content: str
    contentSnippet: str
    guid: str
    isoDate: str


class RssFeedScraperTool(BaseTool):
    """A tool for scraping and parsing RSS feeds into structured JSON items"""

    name: str = "RssFeedScraperTool"
    description: str = (
        "Fetch and parse an RSS feed from a given URL, returning a list of "
        "structured items with title, link, pubDate, content, contentSnippet, "
        "guid, and isoDate. Provide a single url."
    )
    args_schema: Type[BaseModel] = RssFeedScraperInput

    @staticmethod
    def _strip_html(html: str) -> str:
        """Produce a plain-text snippet from an HTML/content string"""
        if not html:
            return ""
        text = re.sub(r"<[^>]+>", " ", html)
        text = re.sub(r"&nbsp;", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _to_iso_date(entry) -> str:
        """Convert a feedparser parsed time struct to an ISO 8601 UTC string"""
        parsed_time = entry.get("published_parsed") or entry.get("updated_parsed")
        if not parsed_time:
            return ""
        dt = datetime(*parsed_time[:6], tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    def _run(
        self,
        url: str,
        **kwargs,
    ) -> dict:
        """
        Fetch and parse a single RSS feed URL.

        Args:
            url: The RSS feed URL to parse

        Returns:
            dict: success status and a list of structured RSS items
        """
        try:
            # Some feeds (esp. behind CDNs/WAFs) reject requests without a
            # browser-like User-Agent, so we set one explicitly for wider compatibility.
            feed = feedparser.parse(
                url,
                request_headers={
                    "User-Agent": (
                        "Mozilla/5.0 (compatible; RssFeedScraperTool/1.0; "
                        "+https://example.com/bot)"
                    )
                },
            )

            if feed.bozo and not feed.entries:
                error_message = str(feed.get("bozo_exception", "Unknown parsing error"))
                logger.warning(
                    "RssFeedScraperTool failed to parse feed: url=%s error=%s",
                    url,
                    error_message,
                )
                return {
                    "success": False,
                    "message": f"Failed to parse RSS feed: {error_message}",
                    "metainfo": {"error": error_message},
                }

            items: List[dict] = []
            for entry in feed.entries:
                title = entry.get("title", "")
                link = entry.get("link", "")
                pub_date = entry.get("published", entry.get("updated", ""))
                raw_content = ""
                if entry.get("content"):
                    raw_content = entry["content"][0].get("value", "")
                elif entry.get("summary"):
                    raw_content = entry.get("summary", "")
                content_snippet = self._strip_html(
                    entry.get("summary", raw_content)
                )
                guid = entry.get("id", entry.get("guid", link))
                iso_date = self._to_iso_date(entry)

                item = RssFeedItem(
                    title=title,
                    link=link,
                    pubDate=pub_date,
                    content=raw_content,
                    contentSnippet=content_snippet,
                    guid=guid,
                    isoDate=iso_date,
                )
                items.append(item.model_dump())

            logger.info(
                "RssFeedScraperTool parsed feed: url=%s item_count=%s",
                url,
                len(items),
            )

            result = {
                "success": True,
                "message": str(items),
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                    "item_count": len(items),
                    "feed_title": feed.feed.get("title", "") if feed.feed else "",
                },
            }

            return result

        except Exception as e:
            error_result = {
                "success": False,
                "message": f"Unexpected error: {str(e)}",
                "metainfo": {"error": f"Unexpected error: {str(e)}"},
            }
            return error_result

    async def _arun(
        self,
        url: str,
        **kwargs,
    ) -> dict:
        """Async version of the tool"""
        return self._run(url, **kwargs)