"""
Tool to retrieve pricing_sample_data rows for a specific sub-category and client SKU.
"""

import json
import logging
import os
from typing import Any, Dict, List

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


ATTRIBUTE_FIELDS = [f"client_attribute_{i}" for i in range(1, 8)]
COMP_ATTRIBUTE_FIELDS = [f"competitor_attribute_{i}" for i in range(1, 8)]


def _format_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize numeric values so they can be serialized to JSON easily."""
    formatted = {}
    for key, value in row.items():
        if value is None:
            formatted[key] = None
        elif isinstance(value, (int, float, str)):
            formatted[key] = value
        else:
            # Convert Decimals or other numeric types to float, keep strings as-is
            try:
                formatted[key] = float(value)
            except (TypeError, ValueError):
                formatted[key] = str(value)
    return formatted


class PricingSampleDataLookupTool(BaseTool):
    """Fetch client and competitor pricing context for a SKU, including detailed specs."""

    name = "pricing_sample_data_lookup_tool"
    description = (
        "Look up pricing_sample_data rows for a given sub_category and client_sku. "
        "Returns the client metadata plus all competitor rows, including pricing and "
        "attribute/spec fields, so downstream agents can determine the best match."
    )

    def _run(self, sub_category: str, client_sku: str) -> str:
        """Retrieve pricing context for a SKU and identify the best competitor."""
        engine = _build_engine()

        sql = text(
            """
            SELECT
                sub_category,
                client_sku,
                client_name,
                client_brand,
                series AS client_series,
                client_list_price,
                client_promo_price,
                client_discount,
                pfv,
                client_attribute_1,
                client_attribute_2,
                client_attribute_3,
                client_attribute_4,
                client_attribute_5,
                client_attribute_6,
                client_attribute_7,
                competitor_brand,
                competitor_retailer,
                competitor_sku,
                competitor_name,
                competitor_list_price,
                competitor_promo_price,
                competitor_discount,
                competitor_attribute_1,
                competitor_attribute_2,
                competitor_attribute_3,
                competitor_attribute_4,
                competitor_attribute_5,
                competitor_attribute_6,
                competitor_attribute_7
            FROM pricing_sample_data
            WHERE sub_category = :sub_category
              AND client_sku = :client_sku
            ORDER BY pfv ASC
            """
        )

        try:
            with engine.connect() as connection:
                result = connection.execute(
                    sql, {"sub_category": sub_category, "client_sku": client_sku}
                )
                rows = [dict(r) for r in result.mappings().all()]
        except Exception as exc:
            logger.exception("Failed to retrieve pricing_sample_data rows.")
            return json.dumps(
                {"error": f"Unable to fetch pricing data: {exc}"}, ensure_ascii=False
            )

        if not rows:
            return json.dumps(
                {
                    "message": "No pricing_sample_data rows found for the provided filters.",
                    "sub_category": sub_category,
                    "client_sku": client_sku,
                },
                ensure_ascii=False,
            )

        formatted_rows = [_format_row(row) for row in rows]

        def _client_field(key: str):
            return formatted_rows[0].get(key)

        client_snapshot = {
            "sub_category": _client_field("sub_category"),
            "client_sku": _client_field("client_sku"),
            "client_name": _client_field("client_name"),
            "client_brand": _client_field("client_brand"),
            "client_series": _client_field("client_series"),
            "client_list_price": _client_field("client_list_price"),
            "client_promo_price": _client_field("client_promo_price"),
            "client_discount": _client_field("client_discount"),
            "specs": {field: _client_field(field) for field in ATTRIBUTE_FIELDS},
        }

        competitors: List[Dict[str, Any]] = []
        for row in formatted_rows:
            pfv_value = row.get("pfv")
            try:
                pfv_float = float(pfv_value) if pfv_value is not None else None
            except (TypeError, ValueError):
                pfv_float = None

            competitors.append(
                {
                    "competitor_brand": row["competitor_brand"],
                    "competitor_retailer": row["competitor_retailer"],
                    "competitor_sku": row["competitor_sku"],
                    "competitor_name": row["competitor_name"],
                    "competitor_list_price": row["competitor_list_price"],
                    "competitor_promo_price": row["competitor_promo_price"],
                    "competitor_discount": row["competitor_discount"],
                    "pfv": row["pfv"],
                    "pfv_delta_from_fair": abs(pfv_float - 1.0) if pfv_float is not None else None,
                    "competitor_specs": {
                        field: row.get(field) for field in COMP_ATTRIBUTE_FIELDS
                    },
                }
            )

        response = {
            "client": client_snapshot,
            "competitors": competitors,
        }

        return json.dumps(response, ensure_ascii=False)

    async def _arun(self, sub_category: str, client_sku: str) -> str:
        raise NotImplementedError("Async execution is not supported for this tool.")

