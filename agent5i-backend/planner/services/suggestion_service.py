"""
Suggestion Service — Domain-driven dynamic prompts with zero-latency design.

Architecture:
  1. In-memory cache (keyed by user_id:domain) → < 5 ms
  2. PostgreSQL DB query                       → < 20 ms
  3. Domain-specific fallback from constants   → < 1 ms (never persisted)

LLM generation runs ONLY in the background. The user-facing response is
NEVER blocked by an LLM call.
"""

import logging
import threading
from datetime import timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4

from django.utils import timezone as dj_timezone

from planner.models import PromptSuggestion

logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

STALE_DAYS = 3
LLM_SUGGESTION_COUNT = 6
MAX_TITLE_LEN = 80
MAX_DESC_LEN = 200
MAX_PROMPT_LEN = 100

# =============================================================================
# IN-MEMORY CACHE
# =============================================================================

_cache: Dict[str, List[Dict[str, Any]]] = {}
_cache_lock = threading.Lock()


def _cache_key(user_id: int, domain: str) -> str:
    return f"{user_id}:{domain}"


def _cache_get(user_id: int, domain: str) -> Optional[List[Dict[str, Any]]]:
    with _cache_lock:
        return _cache.get(_cache_key(user_id, domain))


def _cache_set(user_id: int, domain: str, suggestions: List[Dict[str, Any]]) -> None:
    with _cache_lock:
        _cache[_cache_key(user_id, domain)] = suggestions


# =============================================================================
# DOMAIN FALLBACK SUGGESTIONS
# =============================================================================

DOMAIN_SUGGESTIONS: Dict[str, List[Dict[str, Any]]] = {
    "Supply Chain": [
        {
            "title": "Inventory nearing expiry is not flagged early enough",
            "description": "Map the current monitoring and alert mechanisms.",
            "prompt_text": "Map the current monitoring and alert mechanisms",
        },
        {
            "title": "Forecast changes lead to obsolete stock accumulation",
            "description": "Outline how demand revisions flow through planning and procurement.",
            "prompt_text": "Outline how demand revisions flow through planning",
        },
        {
            "title": "Supplier lead times are unpredictable",
            "description": "Map procurement and supplier communication flows.",
            "prompt_text": "Map procurement and supplier communication flows",
        },
    ],
    "Marketing": [
        {
            "title": "Campaign approvals take too long",
            "description": "Map the approval workflow from brief to launch.",
            "prompt_text": "Map the approval workflow from brief to launch",
        },
        {
            "title": "Content repurposing is manual and inconsistent",
            "description": "Outline how content gets adapted across channels.",
            "prompt_text": "Outline how content gets adapted across channels",
        },
        {
            "title": "Marketing spend attribution is unclear",
            "description": "Map how campaign performance data flows to finance.",
            "prompt_text": "Map how campaign performance data flows to finance",
        },
    ],
}

DEFAULT_DOMAIN = "Supply Chain"


# =============================================================================
# PUBLIC API
# =============================================================================


class SuggestionService:
    """Service for retrieving and managing prompt suggestions."""

    @staticmethod
    def get_suggestions(user, domain: str) -> List[Dict[str, Any]]:
        """
        Return suggestions for user + domain as fast as possible.

        Lookup order:
          1. In-memory cache
          2. Database
          3. Domain-specific fallback
        """
        user_id = user.id

        # Layer 1: memory cache
        cached = _cache_get(user_id, domain)
        if cached is not None:
            logger.debug(
                "suggestions_cache_hit user_id=%s domain=%s count=%d",
                user_id, domain, len(cached),
            )
            return cached

        # Layer 2: database
        try:
            db_rows = (
                PromptSuggestion.objects.filter(
                    user=user,
                    domain=domain,
                    is_active=True,
                )
                .order_by("-created_at")
            )
            if db_rows.exists():
                result = [
                    {
                        "id": str(row.id),
                        "title": row.title,
                        "description": row.description,
                        "prompt_text": row.prompt_text,
                        "created_at": row.created_at.isoformat() if row.created_at else None,
                    }
                    for row in db_rows
                ]
                _cache_set(user_id, domain, result)

                # Check staleness
                newest = db_rows.first()
                if newest and SuggestionService._is_stale(newest):
                    logger.info(
                        "suggestions_refresh_required user_id=%s domain=%s reason=stale",
                        user_id, domain,
                    )
                    SuggestionService._spawn_background_refresh(user, domain)

                logger.debug(
                    "suggestions_db_hit user_id=%s domain=%s count=%d",
                    user_id, domain, len(result),
                )
                return result
        except Exception as exc:
            logger.warning(
                "suggestions_db_query_failed user_id=%s domain=%s error_type=%s",
                user_id, domain, type(exc).__name__, exc_info=True,
            )

        # Layer 3: fallback
        fallback = SuggestionService._fallback_suggestions(domain)
        logger.warning(
            "suggestions_fallback_used user_id=%s domain=%s count=%d",
            user_id, domain, len(fallback),
        )
        return fallback

    @staticmethod
    def ensure_suggestions_fresh(user, domain: str = DEFAULT_DOMAIN) -> None:
        """
        Called at login time. Checks freshness and generates new suggestions
        if stale or missing.
        """
        latest = (
            PromptSuggestion.objects.filter(user=user, domain=domain, is_active=True)
            .order_by("-created_at")
            .first()
        )

        if latest and not SuggestionService._is_stale(latest):
            # Populate cache
            rows = PromptSuggestion.objects.filter(
                user=user, domain=domain, is_active=True
            ).order_by("-created_at")
            _cache_set(
                user.id,
                domain,
                [
                    {
                        "id": str(r.id),
                        "title": r.title,
                        "description": r.description,
                        "prompt_text": r.prompt_text,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                    }
                    for r in rows
                ],
            )
            return

        # Stale or missing — generate
        SuggestionService._generate_and_replace(user, domain)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _is_stale(suggestion: PromptSuggestion) -> bool:
        if not suggestion.created_at:
            return True
        return suggestion.created_at < dj_timezone.now() - timedelta(days=STALE_DAYS)

    @staticmethod
    def _fallback_suggestions(domain: str) -> List[Dict[str, Any]]:
        items = DOMAIN_SUGGESTIONS.get(domain, DOMAIN_SUGGESTIONS.get(DEFAULT_DOMAIN, []))
        return [
            {
                "id": str(uuid4()),
                "title": item["title"],
                "description": item["description"],
                "prompt_text": item["prompt_text"],
                "created_at": None,
            }
            for item in items
        ]

    @staticmethod
    def _spawn_background_refresh(user, domain: str) -> None:
        """Spawn a background thread to regenerate suggestions."""

        def _runner():
            from django.db import connection
            try:
                SuggestionService._generate_and_replace(user, domain)
            finally:
                # Thread-local connections are not auto-closed; release it so
                # background refreshes don't leak DB connections.
                connection.close()

        thread = threading.Thread(target=_runner, daemon=True)
        thread.start()
        logger.info(
            "suggestions_refresh_dispatched user_id=%s domain=%s",
            user.id, domain,
        )

    @staticmethod
    def _generate_and_replace(user, domain: str) -> None:
        """
        Generate new suggestions via LLM and replace old ones.
        Called in background threads or during login warmup.
        """
        try:
            new_suggestions = SuggestionService._call_llm_for_suggestions(user, domain)
            if not new_suggestions:
                logger.warning(
                    "suggestions_refresh_empty user_id=%s domain=%s",
                    user.id, domain,
                )
                return

            # Deactivate old suggestions
            PromptSuggestion.objects.filter(
                user=user, domain=domain, is_active=True
            ).update(is_active=False)

            # Insert new ones
            objs = []
            for item in new_suggestions:
                objs.append(
                    PromptSuggestion(
                        user=user,
                        domain=domain,
                        title=item["title"][:MAX_TITLE_LEN],
                        description=item["description"][:MAX_DESC_LEN],
                        prompt_text=item["prompt_text"][:MAX_PROMPT_LEN],
                        is_active=True,
                    )
                )
            PromptSuggestion.objects.bulk_create(objs)

            # Update cache
            _cache_set(
                user.id,
                domain,
                [
                    {
                        "id": str(o.id),
                        "title": o.title,
                        "description": o.description,
                        "prompt_text": o.prompt_text,
                        "created_at": o.created_at.isoformat() if o.created_at else None,
                    }
                    for o in objs
                ],
            )
            logger.info(
                "suggestions_refresh_completed user_id=%s domain=%s count=%d",
                user.id, domain, len(objs),
            )
        except Exception as exc:
            logger.exception(
                "suggestions_refresh_failed user_id=%s domain=%s error_type=%s",
                user.id, domain, type(exc).__name__,
            )

    @staticmethod
    def _call_llm_for_suggestions(user, domain: str) -> List[Dict[str, Any]]:
        """Call LLM to generate domain-specific prompt suggestions."""
        from planner.services.llm import get_llm_client

        _DOMAIN_LLM_CONTEXT = {
            "Supply Chain": (
                "a supply chain professional. Cover areas like demand planning, "
                "procurement, warehouse management, logistics optimization, inventory "
                "control, supplier management, and distribution."
            ),
            "Marketing": (
                "a marketing professional. Cover areas like campaign development, "
                "content creation, brand strategy, media planning, performance "
                "measurement, audience targeting, and creative optimization."
            ),
        }

        client = get_llm_client()

        system_prompt = (
            "You are a {domain} business process expert. "
            "Generate exactly {count} unique prompt suggestions that help a user "
            "explore process issues, inefficiencies, or improvement opportunities "
            "within the {domain} domain. "
            "Each suggestion must have:\n"
            '  - "title": a concise problem statement (max 80 chars)\n'
            '  - "description": one-sentence context (max 200 chars)\n'
            '  - "prompt_text": a short actionable instruction the user would type '
            "into a chat interface (max 100 chars)\n\n"
            "Return ONLY a JSON object with a single key \"suggestions\" whose value "
            "is an array of objects. No markdown, no explanation."
        ).format(domain=domain, count=LLM_SUGGESTION_COUNT)

        domain_context = _DOMAIN_LLM_CONTEXT.get(domain, f"a {domain} professional")
        user_prompt = (
            "Generate {count} diverse, high-value prompt suggestions for {context}"
        ).format(count=LLM_SUGGESTION_COUNT, context=domain_context)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            response = client.chat_completion(
                messages=messages,
                max_tokens=2000,
                response_format={"type": "json_object"},
            )

            content = response.get("content", "")
            parsed = client.extract_json_from_response(content)

            if not parsed:
                logger.warning("[suggestions] could not parse LLM JSON")
                return []

            items = parsed.get("suggestions", [])
            if not isinstance(items, list):
                return []

            valid = []
            for s in items:
                if not isinstance(s, dict):
                    continue
                title = (s.get("title") or "").strip()
                desc = (s.get("description") or "").strip()
                prompt_text = (s.get("prompt_text") or "").strip()
                if title and prompt_text:
                    valid.append({
                        "title": title[:MAX_TITLE_LEN],
                        "description": desc[:MAX_DESC_LEN],
                        "prompt_text": prompt_text[:MAX_PROMPT_LEN],
                    })

            logger.info("[suggestions] LLM returned %d valid for domain %s", len(valid), domain)
            return valid

        except Exception as exc:
            logger.error("[suggestions] LLM call failed: %s", exc)
            return []
