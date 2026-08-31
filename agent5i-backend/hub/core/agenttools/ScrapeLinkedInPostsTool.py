"""
Tool for scraping LinkedIn company posts via the Apify batch actor.
"""

import os
import logging
from typing import Type

import httpx
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

logger = logging.getLogger(__name__)

BATCH_ACTOR_URL = (
    "https://api.apify.com/v2/acts/"
    "apimaestro~linkedin-company-posts-batch-scraper-no-cookies/"
    "run-sync-get-dataset-items"
)


class ScrapeLinkedInPostsInput(BaseModel):
    company_slug: str = Field(
        description="The LinkedIn company slug (e.g. 'fractal-analytics')"
    )
    limit: int = Field(
        default=20,
        description="Number of posts to fetch (default 20)",
    )


class ScrapeLinkedInPostsTool(BaseTool):
    """Scrape LinkedIn posts for a single company via Apify."""

    name: str = "scrape_linkedin_posts"
    description: str = (
        "Scrape LinkedIn company posts using Apify. "
        "Provide a company slug (the URL-friendly company name from LinkedIn) "
        "and an optional limit. Returns a list of posts with text, date, URL, "
        "and engagement stats."
    )
    args_schema: Type[BaseModel] = ScrapeLinkedInPostsInput

    def _run(self, company_slug: str, limit: int = 20) -> str:
        import asyncio

        return asyncio.run(self._arun(company_slug, limit))

    async def _arun(self, company_slug: str, limit: int = 20) -> str:
        logger.info("scrape_linkedin_posts called: company_slug=%s, limit=%d", company_slug, limit)
        apify_token = os.environ.get("APIFY_TOKEN", "")
        if not apify_token:
            return "Error: APIFY_TOKEN environment variable is not set."
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    f"{BATCH_ACTOR_URL}?token={apify_token}",
                    json={"company_names": [company_slug], "limit": limit},
                )
                response.raise_for_status()
                data = response.json()
            logger.info("Fetched %d posts for %s", len(data), company_slug)
            return str(data)
        except Exception as e:
            logger.error("Error scraping LinkedIn posts: %s", e)
            return f"Error scraping LinkedIn posts for '{company_slug}': {e}"
