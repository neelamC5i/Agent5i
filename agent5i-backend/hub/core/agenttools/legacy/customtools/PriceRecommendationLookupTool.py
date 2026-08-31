"""
Tool to retrieve targeted pricing metrics for price recommendation use cases.
"""

import json
import logging
import os
from typing import Any, Dict

from dotenv import load_dotenv
from langchain_core.tools import BaseTool
from sqlalchemy import create_engine, text

load_dotenv()

logger = logging.getLogger(__name__)


def _build_engine():
    """Create a SQLAlchemy engine using Postgres environment variables."""
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_host = os.getenv("DB_HOST")
    db_name = os.getenv("DB_STAGING_NAME")
    db_port = os.getenv("DB_PORT", "5432")

    if not all([db_user, db_password, db_host, db_name]):
        raise ValueError(
            "Database credentials are missing. Please set DB_USER, DB_PASSWORD, DB_HOST, and DB_STAGING_NAME."
        )

    database_url = f"postgresql://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
    return create_engine(database_url)


def _format_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize numeric values so they can be serialized to JSON easily."""
    formatted = {}
    for key, value in row.items():
        if value is None:
            formatted[key] = None
        elif isinstance(value, (int, float, str)):
            formatted[key] = value
        else:
            try:
                formatted[key] = float(value)
            except (TypeError, ValueError):
                formatted[key] = str(value)
    return formatted


class PriceRecommendationLookupTool(BaseTool):
    """
    Retrieve the minimum set of pricing fields needed to make a price recommendation
    (client promo price, competitor promo price, PFV) for a given client SKU / competitor SKU pair.
    """

    name = "price_recommendation_lookup_tool"
    description = (
        "Fetch client_promo_price, competitor_promo_price, and pfv for a specific "
        "sub_category + client_sku + competitor_sku tuple from pricing_sample_data."
    )

    def _run(self, sub_category: str, client_sku: str, competitor_sku: str) -> str:
        """Return the relevant pricing metrics for a given SKU matchup."""
        engine = _build_engine()

        sql = text(
            """
            SELECT
                sub_category,
                client_sku,
                competitor_sku,
                client_list_price,
                client_promo_price,
                competitor_list_price,
                competitor_promo_price,
                pfv,
                client_discount,
                competitor_discount
            FROM pricing_sample_data
            WHERE sub_category = :sub_category
              AND client_sku = :client_sku
              AND competitor_sku = :competitor_sku
            LIMIT 1
            """
        )

        try:
            with engine.connect() as connection:
                result = connection.execute(
                    sql,
                    {
                        "sub_category": sub_category,
                        "client_sku": client_sku,
                        "competitor_sku": competitor_sku,
                    },
                )
                row = result.mappings().first()
        except Exception as exc:
            logger.exception("Failed to retrieve pricing_sample_data row for recommendation.")
            return json.dumps(
                {"error": f"Unable to fetch pricing data: {exc}"}, ensure_ascii=False
            )

        if row is None:
            return json.dumps(
                {
                    "message": "No pricing_sample_data row found for the provided filters.",
                    "sub_category": sub_category,
                    "client_sku": client_sku,
                    "competitor_sku": competitor_sku,
                },
                ensure_ascii=False,
            )

        return json.dumps(_format_row(dict(row)), ensure_ascii=False)

    async def _arun(self, sub_category: str, client_sku: str, competitor_sku: str) -> str:
        raise NotImplementedError("Async execution is not supported for this tool.")

