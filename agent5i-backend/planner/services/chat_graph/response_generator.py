"""
Response Generator — question generation or summarization based on tracker state.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Tuple

from langchain_core.messages import SystemMessage

from planner.services.llm import ainvoke_llm, build_chat_llm
from planner.services.chat_graph.prompts import (
    QUESTION_GENERATION_PROMPT,
    SUMMARIZATION_PROMPT,
)
from planner.services.chat_graph.state import (
    ALL_DIMENSIONS,
    ChatPipelineState,
    compute_generation_gating,
    escape_braces,
    format_transcript,
)

logger = logging.getLogger(__name__)

# Retry attempts for transient LLM failures (timeout / connection reset).
# `build_chat_llm` sets max_retries=0 so we handle backoff ourselves;
# each attempt rebuilds the LLM because `ainvoke_llm` tears down the http
# client after every call.
_LLM_RETRY_ATTEMPTS = 3
_LLM_RETRY_BACKOFF_SECONDS = (2.0, 5.0)


async def _invoke_with_retry(
    build_llm,
    prompt_text: str,
    *,
    op_name: str,
) -> str:
    """Invoke an LLM with bounded retries on transient errors.

    Why: gpt-5.4 on the Foundry endpoint occasionally exceeds its response
    deadline on longer summarization prompts, and `build_chat_llm` disables
    the SDK's built-in retries to keep per-request timeouts predictable.
    """
    # Import lazily so the module loads even if `openai` retry types shift.
    try:
        from openai import APIConnectionError, APITimeoutError, RateLimitError
        transient = (APITimeoutError, APIConnectionError, RateLimitError)
    except Exception:
        transient = (Exception,)

    last_exc: BaseException | None = None
    for attempt in range(_LLM_RETRY_ATTEMPTS):
        try:
            llm = build_llm()
            response = await ainvoke_llm(llm, [SystemMessage(content=prompt_text)])
            return response.content if hasattr(response, "content") else str(response)
        except transient as exc:
            last_exc = exc
            if attempt == _LLM_RETRY_ATTEMPTS - 1:
                break
            delay = _LLM_RETRY_BACKOFF_SECONDS[min(attempt, len(_LLM_RETRY_BACKOFF_SECONDS) - 1)]
            logger.warning(
                "%s LLM call timed out (attempt %d/%d); retrying in %.1fs",
                op_name, attempt + 1, _LLM_RETRY_ATTEMPTS, delay,
            )
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc

PRIORITY_ORDER: List[List[str]] = [
    ["steps", "actors", "actions"],
    ["business_goals", "stakeholders"],
    ["systems", "decisions", "data_flows"],
    ["upstream_downstream", "handoffs", "integrations", "constraints"],
]


def select_target_dimension(
    tracker: Dict[str, Any],
    dimensions_asked: List[str],
    completion_pct: float,
) -> Tuple[str, float]:
    all_scores: Dict[str, float] = {}
    all_scores.update(tracker.get("intent_details", {}))
    all_scores.update(tracker.get("process_details", {}))
    all_scores.update(tracker.get("dependencies_details", {}))

    for d in ALL_DIMENSIONS:
        all_scores.setdefault(d, 0.0)

    BREADTH_FLOOR = 50.0

    below_floor = [(d, s) for d, s in all_scores.items() if s < BREADTH_FLOOR]
    if below_floor:
        unasked = [(d, s) for d, s in below_floor if d not in dimensions_asked]
        pool = unasked if unasked else below_floor
        target, score = min(pool, key=lambda x: x[1])
        return target, score

    unasked = [(d, s) for d, s in all_scores.items() if d not in dimensions_asked]
    pool = unasked if unasked else list(all_scores.items())
    target, score = min(pool, key=lambda x: x[1])
    return target, score


async def _ask_questions(state: ChatPipelineState) -> Dict[str, Any]:
    cs = state.conversation_state
    tracker = cs.get("tracker", {})
    dimensions_asked = list(cs.get("dimensions_asked", []))
    completion_pct = cs.get("completion_percentage", 0.0)
    conversation_history = state.conversation_history or []
    message = state.message or ""
    domain = state.domain or ""
    process_desc = cs.get("process_description", "")

    gating = compute_generation_gating(cs)
    transcript = format_transcript(conversation_history)
    target_dim, target_dim_score = select_target_dimension(tracker, dimensions_asked, completion_pct)

    prompt_text = QUESTION_GENERATION_PROMPT.format(
        conversation_transcript=transcript,
        latest_message=escape_braces(message),
        domain=escape_braces(domain) if domain else "Unknown",
        target_dimension=target_dim,
        target_dimension_score=target_dim_score,
        tracker_json=escape_braces(str(tracker)),
        dimensions_asked=escape_braces(", ".join(dimensions_asked)) if dimensions_asked else "none yet",
        completion_percentage=completion_pct,
        process_description=escape_braces(process_desc) if process_desc else "Not yet captured",
        can_generate="Yes" if gating["can_generate"] else "No",
    )

    try:
        response_text = await _invoke_with_retry(
            lambda: build_chat_llm(
                node_name="chat.response_generator.question",
                max_tokens=800,
                timeout=60,
            ),
            prompt_text,
            op_name="Question generation",
        )
    except Exception:
        logger.exception("Question generation LLM call failed")
        dim_label = target_dim.replace("_", " ")
        response_text = f"Could you tell me more about the {dim_label} aspect of your process?"

    if target_dim not in dimensions_asked:
        dimensions_asked.append(target_dim)
    cs["dimensions_asked"] = dimensions_asked

    return {
        "response_text": response_text,
        "dimensions_asked": dimensions_asked,
        "conversation_state": cs,
    }


async def _summarize_steps(state: ChatPipelineState) -> Dict[str, Any]:
    cs = state.conversation_state
    conversation_history = state.conversation_history or []
    domain = state.domain or ""
    process_desc = cs.get("process_description", "")
    elements = cs.get("elements", {})
    tracker = cs.get("tracker", {})

    transcript = format_transcript(conversation_history)

    prompt_text = SUMMARIZATION_PROMPT.format(
        conversation_transcript=transcript,
        domain=escape_braces(domain) if domain else "Unknown",
        process_description=escape_braces(process_desc) if process_desc else "Not yet captured",
        elements_json=escape_braces(json.dumps(elements, indent=2)) if elements else "{}",
        tracker_json=escape_braces(json.dumps(tracker, indent=2)),
    )

    summary_text = await _invoke_with_retry(
        lambda: build_chat_llm(
            node_name="chat.response_generator.summary",
            max_tokens=4000,
            timeout=120,
        ),
        prompt_text,
        op_name="Summarization",
    )

    cs["phase"] = "confirmation"
    cs["summary_shown"] = True

    return {
        "response_text": summary_text,
        "phase": "confirmation",
        "conversation_state": cs,
    }


async def response_generator(state: ChatPipelineState) -> Dict[str, Any]:
    """LangGraph node: generate a response — either a question or a summary."""
    cs = state.conversation_state
    gating = compute_generation_gating(cs)
    # force_generate is routed at input_node straight to blueprint_generator, so
    # this node only runs on the normal conversation path — gating alone decides.
    is_complete = gating["can_generate"]

    if is_complete:
        return await _summarize_steps(state)

    # Upload-discovery seed queue
    if cs.get("upload_discovery_active"):
        if cs.get("clarify_question"):
            cs["clarify_question"] = None
        pending = list(cs.get("pending_clarifications") or [])
        if pending:
            next_question = pending.pop(0)
            cs["pending_clarifications"] = pending
            return {
                "response_text": next_question,
                "conversation_state": cs,
            }

    return await _ask_questions(state)
