"""
Vector store services for the planner module.

Provides:
  - AzureEmbeddingService: embeddings with caching and hash fallback
  - PlannerSearchClient: Azure AI Search wrapper for vector/text search
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import threading
from typing import Any, Dict, List, Optional

from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

from hub.config import PLANNER_CONFIG, PLANNER_DOMAIN_INDEX_MAP

logger = logging.getLogger(__name__)

# Resolve planner config values
_AZURE_OPENAI_ENDPOINT = PLANNER_CONFIG.get("azure_openai_embedding_endpoint", "")
_AZURE_OPENAI_API_KEY = PLANNER_CONFIG.get("azure_openai_embedding_api_key", "")
_AZURE_OPENAI_API_VERSION = PLANNER_CONFIG.get(
    "azure_openai_embedding_api_version", "2024-02-01"
)
_AZURE_OPENAI_EMBEDDING_MODEL = PLANNER_CONFIG["azure_openai_embedding_model"]
_AZURE_SEARCH_ENDPOINT = PLANNER_CONFIG["azure_search_endpoint"]
_AZURE_SEARCH_API_KEY = PLANNER_CONFIG["azure_search_api_key"]

# ---------------------------------------------------------------------------
# Retry helpers
# ---------------------------------------------------------------------------

try:
    from openai import (
        APIConnectionError,
        APITimeoutError,
        InternalServerError,
        RateLimitError,
    )

    _EMBED_RETRY_TYPES = (
        APIConnectionError,
        APITimeoutError,
        InternalServerError,
        RateLimitError,
    )
except Exception:
    _EMBED_RETRY_TYPES = tuple()


def _is_transient_embed_error(exc: BaseException) -> bool:
    if _EMBED_RETRY_TYPES and isinstance(exc, _EMBED_RETRY_TYPES):
        return True
    msg = str(exc).lower()
    return any(k in msg for k in (
        "429", "rate limit", "timeout", "timed out",
        "503", "502", "500", "connection", "network",
    ))


_embed_retry = retry(
    reraise=True,
    retry=retry_if_exception(_is_transient_embed_error),
    stop=stop_after_attempt(3),
    wait=wait_random_exponential(multiplier=1.0, max=8.0),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)

try:
    from openai import AzureOpenAI

    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    logger.info("[PLANNER_EMBED] openai SDK not installed — using hash-based fallback")


# ---------------------------------------------------------------------------
# Azure Embedding Service
# ---------------------------------------------------------------------------


class AzureEmbeddingService:
    """Azure OpenAI embedding service with caching and hash fallback."""

    DIMENSIONS = 1536

    def __init__(self, model_name: str = "text-embedding-ada-002"):
        self.model_name = model_name
        self.dimensions = self.DIMENSIONS
        self._cache: Dict[str, List[float]] = {}
        self._state_lock = threading.Lock()
        self.client = None
        self.use_azure = False

        self.azure_endpoint = _AZURE_OPENAI_ENDPOINT
        self.azure_api_key = _AZURE_OPENAI_API_KEY
        self.deployment = _AZURE_OPENAI_EMBEDDING_MODEL or model_name

        if OPENAI_AVAILABLE and self.azure_endpoint and self.azure_api_key:
            try:
                self.client = AzureOpenAI(
                    azure_endpoint=self.azure_endpoint,
                    api_key=self.azure_api_key,
                    api_version=_AZURE_OPENAI_API_VERSION,
                    timeout=30.0,
                )
                self.use_azure = True
                logger.info(
                    "planner_embedding_client_ready deployment=%s api_version=%s",
                    self.deployment, _AZURE_OPENAI_API_VERSION,
                )
            except Exception:
                logger.exception(
                    "planner_embedding_client_init_failed fallback=hash"
                )
        else:
            logger.warning("planner_embedding_configuration_missing fallback=hash")

    def embed_text(self, text: str) -> List[float]:
        """Generate an embedding for text."""
        if not text or not text.strip():
            return [0.0] * self.dimensions

        cache_key = hashlib.md5(text.encode()).hexdigest()
        if cache_key in self._cache:
            return self._cache[cache_key]

        if self.use_azure:
            try:
                embedding = self._azure_embedding(text)
            except Exception as exc:
                # A permanent deployment/configuration failure will affect every
                # query. Open the circuit once so later catalog lookups can use
                # keyword search instead of repeating the same failed request.
                if not _is_transient_embed_error(exc):
                    with self._state_lock:
                        was_enabled = self.use_azure
                        self.use_azure = False
                    if was_enabled:
                        logger.error(
                            "planner_embedding_disabled deployment=%s error_type=%s fallback=text_search",
                            self.deployment, type(exc).__name__, exc_info=True,
                        )
                raise
        else:
            embedding = self._simple_embedding(text)

        self._cache[cache_key] = embedding
        return embedding

    @_embed_retry
    def _azure_embedding(self, text: str) -> List[float]:
        """Call Azure OpenAI embedding API."""
        response = self.client.embeddings.create(
            model=self.deployment,
            input=[text],
        )
        return response.data[0].embedding

    def _simple_embedding(self, text: str) -> List[float]:
        """Hash-based deterministic embedding fallback."""
        h = hashlib.sha256(text.encode()).hexdigest()
        embedding = []
        for i in range(0, min(len(h), self.dimensions * 2), 2):
            val = int(h[i : i + 2], 16) / 255.0
            embedding.append(val * 2 - 1)
        while len(embedding) < self.dimensions:
            extend_h = hashlib.sha256(f"{text}_{len(embedding)}".encode()).hexdigest()
            for i in range(0, min(len(extend_h), (self.dimensions - len(embedding)) * 2), 2):
                val = int(extend_h[i : i + 2], 16) / 255.0
                embedding.append(val * 2 - 1)
        return embedding[: self.dimensions]

    def embed_batch(self, texts: List[str], batch_size: int = 16) -> List[List[float]]:
        """Embed multiple texts."""
        results = []
        for text in texts:
            results.append(self.embed_text(text))
        return results

    def embed_query(self, query: str, context: str = "") -> List[float]:
        """Embed a search query, optionally prepending context."""
        full_text = f"{context} {query}".strip() if context else query
        return self.embed_text(full_text)

    def embed_process(self, process_data: Dict[str, Any]) -> List[float]:
        """Embed a process map by serialising key fields."""
        parts = []
        if process_data.get("name"):
            parts.append(process_data["name"])
        if process_data.get("description"):
            parts.append(process_data["description"])
        for node in process_data.get("nodes", []):
            if isinstance(node, dict):
                parts.append(node.get("name", "") + " " + node.get("description", ""))
        return self.embed_text(" ".join(parts))

    @staticmethod
    def similarity(embedding1: List[float], embedding2: List[float]) -> float:
        """Cosine similarity between two embeddings."""
        dot = sum(a * b for a, b in zip(embedding1, embedding2))
        norm1 = math.sqrt(sum(a * a for a in embedding1))
        norm2 = math.sqrt(sum(b * b for b in embedding2))
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return dot / (norm1 * norm2)

    def clear_cache(self) -> None:
        self._cache.clear()

    def get_info(self) -> Dict[str, Any]:
        return {
            "model": self.model_name,
            "dimensions": self.dimensions,
            "use_azure": self.use_azure,
            "cache_size": len(self._cache),
        }


# Embedding singleton
_embedding_service: Optional[AzureEmbeddingService] = None


def get_embedding_service() -> AzureEmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = AzureEmbeddingService()
    return _embedding_service


# ---------------------------------------------------------------------------
# Azure AI Search Client
# ---------------------------------------------------------------------------

try:
    from azure.search.documents import SearchClient
    from azure.search.documents.models import VectorizedQuery
    from azure.core.credentials import AzureKeyCredential
    from azure.core.exceptions import HttpResponseError

    AZURE_SEARCH_AVAILABLE = True
except ImportError:
    AZURE_SEARCH_AVAILABLE = False
    logger.warning("azure-search-documents not installed. Vector search unavailable.")


# The curated catalog index was written by the OLD pipeline via langchain's
# AzureSearch with FIELDS_CONTENT_VECTOR = "embedding". Each row stores:
#   - "embedding": the content vector (NOT "content_vector")
#   - "content":   the page content (used as the item description)
#   - "metadata":  a JSON STRING holding {"id", "name", "type", ...}
# Mirror backend/infrastructure/vector_store/embedding.py:144-156 on read.
_CONTENT_VECTOR_FIELD = "embedding"


def _parse_catalog_row(result: Any) -> Dict[str, Any]:
    """Normalise a raw Azure Search row into a flat catalog item.

    The curated index keeps id/name/type inside a JSON-encoded ``metadata``
    field and the description text in ``content``. Reading the top-level
    ``name``/``description`` fields (as the migrated code did) returned blanks
    because those columns don't exist in this index.
    """
    metadata_raw = result.get("metadata", "{}")
    try:
        metadata = (
            json.loads(metadata_raw)
            if isinstance(metadata_raw, str)
            else (metadata_raw or {})
        )
    except (json.JSONDecodeError, TypeError) as exc:
        logger.warning(
            "vector_store: malformed catalog metadata JSON for row id=%r — "
            "id/name/type may be lost. %s",
            result.get("id", "?"),
            exc,
        )
        metadata = {}

    return {
        "id": metadata.get("id") or result.get("id", ""),
        "name": metadata.get("name") or result.get("name", ""),
        "type": metadata.get("type"),
        "description": result.get("content", "") or result.get("description", ""),
        "content": result.get("content", ""),
        "score": result.get("@search.score", 0.0),
        "metadata": metadata,
    }


class PlannerSearchClient:
    """Thin wrapper over Azure AI Search for planner catalog queries."""

    def __init__(self):
        self._clients: Dict[str, Any] = {}

        if not AZURE_SEARCH_AVAILABLE:
            logger.warning("[PlannerSearch] SDK not available")
            return

        if not _AZURE_SEARCH_ENDPOINT or not _AZURE_SEARCH_API_KEY:
            logger.warning("[PlannerSearch] Azure Search credentials not configured")
            return

        credential = AzureKeyCredential(_AZURE_SEARCH_API_KEY)
        for domain, index_name in PLANNER_DOMAIN_INDEX_MAP.items():
            try:
                self._clients[domain] = SearchClient(
                    endpoint=_AZURE_SEARCH_ENDPOINT,
                    index_name=index_name,
                    credential=credential,
                )
                logger.info("[PlannerSearch] Index '%s' ready for domain '%s'", index_name, domain)
            except Exception:
                logger.exception("[PlannerSearch] Failed to init client for index '%s'", index_name)

    def _resolve_client(self, domain: str):
        """Resolve the SearchClient for a domain, with case/whitespace tolerance
        and a default fallback.

        The OLD backend mapped any non-"Supply Chain" domain to the marketing
        index (it always picked *some* index). The migrated dict lookup returned
        ``None`` for any unexpected domain string and silently yielded zero
        results. This restores that behaviour: exact match first, then a
        case-insensitive match, then fall back to the "Supply Chain" index.
        """
        if domain:
            client = self._clients.get(domain)
            if client:
                return client
            target = domain.strip().lower()
            for key, client in self._clients.items():
                if key.strip().lower() == target:
                    return client
        return self._clients.get("Supply Chain")

    def vector_search(
        self,
        domain: str,
        query_text: str,
        top_k: int = 5,
        filter_expr: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Perform a vector similarity search against the domain's index."""
        client = self._resolve_client(domain)
        if not client:
            logger.warning("[PlannerSearch] No client for domain '%s'", domain)
            return []

        try:
            embedding_service = get_embedding_service()
            if not embedding_service.use_azure:
                logger.info(
                    "planner_vector_search_fallback domain=%s reason=embedding_unavailable fallback=text_search",
                    domain,
                )
                return self.text_search(domain, query_text, top_k)
            query_vector = embedding_service.embed_text(query_text)

            vector_query = VectorizedQuery(
                vector=query_vector,
                k_nearest_neighbors=top_k,
                fields=_CONTENT_VECTOR_FIELD,
            )

            results = client.search(
                search_text=None,
                vector_queries=[vector_query],
                top=top_k,
                filter=filter_expr,
            )

            items = [_parse_catalog_row(result) for result in results]
            logger.info(
                "[PlannerSearch] vector_search domain='%s' returned %d rows",
                domain, len(items),
            )
            return items

        except Exception as exc:
            logger.warning(
                "planner_vector_search_fallback domain=%s error_type=%s fallback=text_search",
                domain, type(exc).__name__,
            )
            return self.text_search(domain, query_text, top_k)

    def text_search(
        self,
        domain: str,
        query_text: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Perform a keyword text search against the domain's index."""
        client = self._resolve_client(domain)
        if not client:
            return []

        try:
            results = client.search(
                search_text=query_text,
                top=top_k,
            )
            items = [_parse_catalog_row(result) for result in results]
            logger.info(
                "planner_text_search_completed domain=%s result_count=%d",
                domain, len(items),
            )
            return items
        except Exception:
            logger.exception("[PlannerSearch] Text search failed for domain '%s'", domain)
            return []


# Search singleton
_search_client: Optional[PlannerSearchClient] = None


def get_search_client() -> PlannerSearchClient:
    global _search_client
    if _search_client is None:
        _search_client = PlannerSearchClient()
    return _search_client
