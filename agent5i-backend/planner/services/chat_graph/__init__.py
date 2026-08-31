"""
Chat pipeline — invokes the LangGraph chat pipeline graph.

Public API:
    run_chat_pipeline(message, domain, user_id, conversation_history,
                      conversation_state, force_generate) -> Dict
"""

import logging
import time
from typing import Any, Dict, List, Optional

from asgiref.sync import async_to_sync

from planner.services.chat_graph.graph import get_chat_pipeline_graph
from planner.services.chat_graph.state import init_conversation_state

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Supported domains
# ---------------------------------------------------------------------------

SUPPORTED_DOMAINS = ["Supply Chain", "Marketing"]
DEFAULT_DOMAIN = "Supply Chain"


def resolve_user_domain(user) -> str:
    """Map the user's Django group to a planner domain (authoritative).

    Group names are expected to match SUPPORTED_DOMAINS exactly; matching is
    case-insensitive. Falls back to DEFAULT_DOMAIN if no group matches.
    """
    if user and getattr(user, "is_authenticated", False):
        supported = {d.lower(): d for d in SUPPORTED_DOMAINS}
        for name in user.groups.values_list("name", flat=True):
            match = supported.get((name or "").strip().lower())
            if match:
                return match
    return DEFAULT_DOMAIN


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def _ainvoke_graph(graph, input_state: Dict[str, Any]) -> Dict[str, Any]:
    """Run the graph inside the freshly-created event loop.

    Kept as a tiny wrapper so any async LLM/httpx clients constructed during
    the invocation live and die entirely within the same running loop. Do NOT
    cache LangChain LLM objects across calls to this function — every
    invocation gets a new loop, and reused async httpx clients bound to a
    previous (now-closed) loop are exactly what caused the original bug.
    """
    return await graph.ainvoke(input_state)


def run_chat_pipeline(
    message: str,
    domain: str,
    user_id: str,
    conversation_history: List[Dict[str, str]],
    conversation_state: Optional[Dict[str, Any]] = None,
    force_generate: bool = False,
) -> Dict[str, Any]:
    """
    Run the chat pipeline synchronously (wraps async LangGraph invocation).

    Returns the final_output dict from the output_node.
    """
    graph = get_chat_pipeline_graph()
    started_at = time.monotonic()
    logger.info(
        "chat_pipeline_started user_id=%s domain=%s history_count=%d force_generate=%s has_state=%s",
        user_id, domain or DEFAULT_DOMAIN, len(conversation_history or []),
        force_generate, bool(conversation_state),
    )

    input_state = {
        "message": message,
        "domain": domain or DEFAULT_DOMAIN,
        "user_id": user_id,
        "conversation_history": conversation_history or [],
        "force_generate": force_generate,
        "initial_conversation_state": conversation_state,
    }

    try:
        # Bridge into the async graph from Django's sync WSGI thread.
        #
        # We use `asgiref.async_to_sync` (NOT `asyncio.run`) because `asyncio.run`
        # creates and CLOSES a fresh event loop on every call. On Windows with
        # the ProactorEventLoop, httpx.AsyncClient's connection pool (inside
        # openai.AsyncOpenAI inside ChatOpenAI) holds TLS transports whose
        # finalizers `loop.call_soon(...)` on the loop that created them. If
        # that loop is closed by the time the next request tries to reuse or
        # clean up any of those connections, we get:
        #   RuntimeError: Event loop is closed
        # which the OpenAI SDK re-raises as APIConnectionError.
        #
        # async_to_sync maintains a persistent event loop per thread, so the
        # loop stays alive across requests and httpx.AsyncClient's cleanup
        # path never sees a closed loop.
        result = async_to_sync(_ainvoke_graph)(graph, input_state)

        final_output = result.get("final_output", {})
        if not final_output:
            # Fallback — build minimal response
            final_output = {
                "messages": [{"role": "assistant", "content": "I'm having trouble processing that. Could you try again?"}],
                "conversation_state": conversation_state or init_conversation_state(domain),
                "blueprint": None,
                "stats": {},
            }
            logger.warning(
                "chat_pipeline_fallback user_id=%s domain=%s reason=missing_final_output",
                user_id, domain or DEFAULT_DOMAIN,
            )

        logger.info(
            "chat_pipeline_completed user_id=%s domain=%s duration_ms=%d has_blueprint=%s has_error=%s",
            user_id, domain or DEFAULT_DOMAIN,
            int((time.monotonic() - started_at) * 1000),
            bool(final_output.get("blueprint")), bool(final_output.get("error")),
        )

        return final_output

    except Exception as exc:
        logger.exception(
            "chat_pipeline_failed user_id=%s domain=%s duration_ms=%d",
            user_id, domain or DEFAULT_DOMAIN,
            int((time.monotonic() - started_at) * 1000),
        )
        return {
            "messages": [{"role": "assistant", "content": "Something went wrong. Please try again."}],
            "conversation_state": conversation_state or init_conversation_state(domain),
            "blueprint": None,
            "stats": {},
            "error": str(exc),
        }
