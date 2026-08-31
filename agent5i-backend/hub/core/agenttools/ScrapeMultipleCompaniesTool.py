"""
Tool for scraping LinkedIn posts for multiple companies via the Apify batch actor.
"""

import os
import logging
from typing import List, Type

import httpx
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

logger = logging.getLogger(__name__)

BATCH_ACTOR_URL = (
    "https://api.apify.com/v2/acts/"
    "apimaestro~linkedin-company-posts-batch-scraper-no-cookies/"
    "run-sync-get-dataset-items"
)


class ScrapeMultipleCompaniesInput(BaseModel):
    company_slugs: List[str] = Field(
        description="List of LinkedIn company slugs (e.g. ['fractal-analytics', 'google'])"
    )
    limit: int = Field(
        default=20,
        description="Number of posts to fetch per company (default 20)",
    )


class ScrapeMultipleCompaniesTool(BaseTool):
    """Scrape LinkedIn posts for multiple companies via Apify."""

    name: str = "scrape_multiple_companies"
    description: str = (
        "Scrape LinkedIn posts for multiple companies in a single batch request "
        "using Apify. Provide a list of company slugs and an optional limit. "
        "Returns a dict keyed by company slug, each mapping to a list of posts "
        "with text, date, URL, and engagement stats."
    )
    args_schema: Type[BaseModel] = ScrapeMultipleCompaniesInput

    def _run(self, company_slugs: List[str], limit: int = 20) -> str:
        import asyncio

        return asyncio.run(self._arun(company_slugs, limit))

    async def _arun(self, company_slugs: List[str], limit: int = 20) -> str:
        logger.info("scrape_multiple_companies called: slugs=%s, limit=%d", company_slugs, limit)
        apify_token = os.environ.get("APIFY_TOKEN", "")
        if not apify_token:
            return "Error: APIFY_TOKEN environment variable is not set."
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                response = await client.post(
                    f"{BATCH_ACTOR_URL}?token={apify_token}",
                    json={"company_names": company_slugs, "limit": limit},
                )
                response.raise_for_status()
                all_posts = response.json()

            results = {slug: [] for slug in company_slugs}
            for post in all_posts:
                author_name = post.get("author", {}).get("name", "").lower().replace(" ", "-")
                for slug in company_slugs:
                    if slug.lower() in author_name or author_name in slug.lower():
                        results[slug].append(post)
                        break

            for slug in company_slugs:
                logger.info("Fetched %d posts for %s", len(results[slug]), slug)
            return str(results)
        except Exception as e:
            logger.error("Error scraping multiple companies: %s", e)
            return f"Error scraping multiple companies: {e}"
