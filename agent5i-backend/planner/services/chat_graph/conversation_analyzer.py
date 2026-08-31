"""
Conversation Analyzer — classify intent and extract structured elements.

Handles "new", "gathering", "confirmation", and "refinement" phases.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict

import logging

from langchain_core.messages import SystemMessage

from planner.services.llm import ainvoke_llm, build_chat_llm, extract_json_from_llm_response
from planner.services.chat_graph.prompts import (
    INFO_GATHERING_PROMPT,
    INTENT_EXTRACTION_PROMPT,
    REFINEMENT_CLASSIFIER_PROMPT,
)
from planner.services.chat_graph.state import (
    ChatPipelineState,
    ConversationAnalysis,
    append_refinement_feedback,
    compute_reimagine_gating,
    escape_braces,
    format_transcript,
)

logger = logging.getLogger(__name__)

_CONFIRM_KEYWORDS = {
    "yes", "yep", "yeah", "sure", "go ahead", "generate",
    "looks good", "that's right", "correct", "confirmed",
    "let's go", "proceed", "do it", "perfect", "fine",
}

_DENY_KEYWORDS = {
    "no", "nope", "wait", "not yet", "hold on", "change",
    "actually", "let me add", "more", "also", "i forgot",
}


def _get_llm(max_tokens: int = 1024, timeout: int = 30):
    return build_chat_llm(
        node_name="chat.conversation_analyzer",
        max_tokens=max_tokens,
        timeout=timeout,
    )


def _matches_keyword(message: str, keyword: str) -> bool:
    escaped = re.escape(keyword).replace(r"\ ", r"\s+")
    return re.search(rf"(?<!\w){escaped}(?!\w)", message) is not None


def _matches_any_keyword(message: str, keywords: set) -> bool:
    return any(_matches_keyword(message, kw) for kw in keywords)


async def _extract_intent(state: ChatPipelineState) -> Dict[str, Any]:
    message = state.message
    cs = state.conversation_state
    conversation_history = state.conversation_history or []
    domain = state.domain or ""

    transcript = format_transcript(conversation_history)

    prompt_text = INTENT_EXTRACTION_PROMPT.format(
        conversation_transcript=transcript,
        latest_message=escape_braces(message),
        turn_count=cs.get("turn_count", 0),
        domain=escape_braces(domain) if domain else "Unknown",
    )

    try:
        llm = _get_llm()
        structured_llm = llm.with_structured_output(
            ConversationAnalysis, method="function_calling"
        )
        analysis: ConversationAnalysis = await ainvoke_llm(
            structured_llm,
            [SystemMessage(content=prompt_text)],
            base_llm=llm,
        )
        analysis_dict = analysis.model_dump()
    except Exception:
        logger.exception("Intent extraction LLM call failed")
        analysis_dict = ConversationAnalysis(intent="generate_response").model_dump()

    intent_type = analysis_dict.get("intent", "generate_response")

    if intent_type == "greeting":
        greeting_text = analysis_dict.get("greeting_response") or (
            "Hey there! I'm your process design partner.\n\n"
            "Tell me what you're working on \u2013 I can help with any kind of "
            "workflow: invoice processing, approvals, onboarding, deployments, "
            "patient intake, order fulfillment, or something completely custom.\n\n"
            "What would you like to build?"
        )
        return {
            "response_text": greeting_text,
            "route": "early_exit",
            "conversation_state": cs,
        }

    if intent_type == "end_signal":
        completion_pct = cs.get("completion_percentage", 0)
        if completion_pct > 50:
            text = (
                "Got it! You can click **Generate Process Map** whenever "
                "you're ready, or feel free to add more details."
            )
            # Mark the summary as shown so downstream nodes don't re-offer it
            # (restores OLD backend conversation_analyzer behaviour).
            cs["summary_shown"] = True
        else:
            text = (
                "No problem! If you'd like to continue later, just come back "
                "and pick up where you left off."
            )
        return {
            "response_text": text,
            "route": "early_exit",
            "conversation_state": cs,
        }

    obj_desc = analysis_dict.get("objective_description")
    if obj_desc:
        cs["intent"] = obj_desc
        cs["process_name"] = obj_desc[:80]

    detected_domain = analysis_dict.get("detected_domain")
    if detected_domain and not cs.get("domain"):
        cs["domain"] = detected_domain

    cs["phase"] = "gathering"

    # Populate process_description and elements from the first message so
    # update_tracker has real content to score against on turn 1. Without this,
    # cs["process_description"] stays empty and the tracker LLM sees
    # "Not yet captured" even when the user sent a detailed upfront description.
    gather_result = await _gather_info(state)
    cs["process_description"] = gather_result.get("process_description", "")
    cs["elements"] = gather_result.get("elements", {})
    if gather_result.get("process_name"):
        cs["process_name"] = gather_result["process_name"]

    return {
        "phase": "gathering",
        "intent": cs.get("intent", ""),
        "process_name": cs.get("process_name", ""),
        "process_description": cs.get("process_description", ""),
        "elements": cs.get("elements", {}),
        "conversation_state": cs,
        "domain": cs.get("domain", domain),
        "route": "continue",
    }


async def _gather_info(state: ChatPipelineState) -> Dict[str, Any]:
    cs = state.conversation_state
    conversation_history = state.conversation_history or []
    message = state.message or ""
    domain = state.domain or ""
    existing_elements = cs.get("elements", {})
    process_desc = cs.get("process_description", "")

    transcript = format_transcript(conversation_history)

    prompt_text = INFO_GATHERING_PROMPT.format(
        conversation_transcript=transcript,
        latest_message=escape_braces(message),
        domain=escape_braces(domain) if domain else "Unknown",
        existing_elements=escape_braces(json.dumps(existing_elements, indent=2)) if existing_elements else "{}",
        process_description=escape_braces(process_desc) if process_desc else "Not yet captured",
    )

    max_retries = 2
    for attempt in range(1, max_retries + 1):
        try:
            llm = _get_llm(max_tokens=2048, timeout=45)
            response = await ainvoke_llm(llm, [SystemMessage(content=prompt_text)])
            raw = response.content if hasattr(response, "content") else str(response)

            data = extract_json_from_llm_response(raw)
            if data is None:
                if attempt == max_retries:
                    logger.warning("conversation_analyzer: gather JSON parse exhausted")
                continue

            new_process_desc = data.get("process_description", process_desc)
            new_elements = data.get("elements", existing_elements)
            process_name = data.get("process_name", cs.get("process_name", ""))

            cs["process_description"] = new_process_desc
            cs["elements"] = new_elements
            if process_name:
                cs["process_name"] = process_name
            break

        except Exception:
            logger.exception("conversation_analyzer: gather LLM failed (attempt %d)", attempt)

    return {
        "process_description": cs.get("process_description", ""),
        "process_name": cs.get("process_name", ""),
        "elements": cs.get("elements", {}),
        "conversation_state": cs,
        "route": "continue",
    }


async def _handle_confirmation(state: ChatPipelineState) -> Dict[str, Any]:
    cs = state.conversation_state
    message = (state.message or "").strip().lower()

    if _matches_any_keyword(message, _CONFIRM_KEYWORDS):
        return {"route": "generate", "conversation_state": cs}

    if _matches_any_keyword(message, _DENY_KEYWORDS):
        cs["phase"] = "gathering"
        cs["summary_shown"] = False
        result = await _gather_info(state)
        result["route"] = "continue"
        return result

    # Ambiguous — treat as gathering
    result = await _gather_info(state)
    result["route"] = "continue"
    return result


async def _handle_refinement(state: ChatPipelineState) -> Dict[str, Any]:
    cs = state.conversation_state
    message = (state.message or "").strip()
    conversation_history = state.conversation_history or []

    blueprint = cs.get("current_blueprint") or {}
    nodes = blueprint.get("nodes", []) if isinstance(blueprint, dict) else []
    edges = blueprint.get("edges", []) if isinstance(blueprint, dict) else []

    node_lines = []
    for n in nodes:
        if isinstance(n, dict):
            nid = n.get("id", "?")
            name = n.get("name") or n.get("label") or nid
            node_lines.append(f"- {nid}: \"{name}\"")

    edge_lines = []
    for e in edges:
        if isinstance(e, dict):
            edge_lines.append(f"- {e.get('source','?')} -> {e.get('target','?')}")

    node_summary = "\n".join(node_lines) if node_lines else "(no nodes)"
    edge_summary = "\n".join(edge_lines) if edge_lines else "(no edges)"

    recent = format_transcript(conversation_history[-6:], empty_label="(no prior turns)")
    prior_entries = cs.get("refinement_feedback", [])
    prior = "(none)"
    if prior_entries:
        lines = [f"{i}. {e.get('intent_summary','')}" for i, e in enumerate(prior_entries[-10:], 1)]
        prior = "\n".join(lines)

    prompt_text = REFINEMENT_CLASSIFIER_PROMPT.format(
        blueprint_node_summary=escape_braces(node_summary),
        blueprint_edge_summary=escape_braces(edge_summary),
        recent_conversation=escape_braces(recent),
        prior_refinements=escape_braces(prior),
        user_message=escape_braces(message) if message else "(empty)",
    )

    classification = "ambiguous"
    delta_type = "general"
    intent_summary = ""
    answer_message = None

    try:
        llm = _get_llm(max_tokens=512, timeout=30)
        response = await ainvoke_llm(llm, [SystemMessage(content=prompt_text)])
        raw = response.content if hasattr(response, "content") else str(response)
        data = extract_json_from_llm_response(raw)
        if data is None:
            logger.warning("refinement classifier: JSON parse failed; defaulting to ambiguous")
            data = {}
        classification = data.get("classification", "ambiguous")
        delta_type = data.get("type", "general")
        intent_summary = data.get("intent_summary", "")
        answer_message = data.get("answer_message")
    except Exception:
        logger.exception("refinement classifier failed")

    if classification == "clear_refinement":
        append_refinement_feedback(
            cs,
            user_message=message,
            intent_summary=intent_summary or message[:120],
            delta_type=delta_type,
        )
        cs["last_refinement_class"] = "acknowledged"
        cs["clarify_question"] = None

        # Upload-doc handoff: synthesis seeds a queue of clarifying questions.
        # Once the user answers the current one, advance to the next so the
        # discovery interview keeps flowing instead of stalling on the first
        # captured change.
        pending = cs.get("pending_clarifications") or []
        next_question = None
        if pending:
            next_question = pending[0]
            cs["pending_clarifications"] = pending[1:]
            cs["clarify_question"] = next_question

        if next_question:
            response_text = (
                (f"Got it — I'll incorporate \"{intent_summary}\". " if intent_summary
                 else "Got it. ")
                + f"Next question: {next_question}"
            )
        else:
            response_text = (
                f"Got it — I'll incorporate \"{intent_summary}\" "
                "when you click **Regenerate As-Is**."
            ) if intent_summary else (
                "Got it — I'll incorporate that change when you click "
                "**Regenerate As-Is**."
            )
        return {
            "response_text": response_text,
            "route": "early_exit",
            "conversation_state": cs,
        }

    if classification == "map_question":
        cs["last_refinement_class"] = None
        cs["clarify_question"] = None
        response_text = answer_message or "Let me know if you'd like to make changes to the map."
        return {
            "response_text": response_text,
            "route": "early_exit",
            "conversation_state": cs,
        }

    # ambiguous or unrelated
    cs["last_refinement_class"] = "clarify"
    response_text = (
        "I'm not sure what change you'd like to make. Could you be more specific "
        "about which step or connection you want to modify?"
    )
    return {
        "response_text": response_text,
        "route": "early_exit",
        "conversation_state": cs,
    }


# ---------------------------------------------------------------------------
# Unified LangGraph node
# ---------------------------------------------------------------------------


async def conversation_analyzer(state: ChatPipelineState) -> Dict[str, Any]:
    cs = state.conversation_state
    phase = state.phase or cs.get("phase", "new")

    # PRODUCT DECISION (intentional — do NOT remove without product sign-off):
    # Post-generation refinement: once a blueprint exists, every new user
    # message is refinement chat. This deliberately skips any confirmation/
    # summary phase after generation. The blueprint_generator runs only via the
    # force_generate path (Regenerate As-Is button), which skips this node
    # entirely. Without this promotion the conversation can sit in a non-
    # refinement phase after a regenerate, so the next message is never
    # classified as a clear_refinement and refinement_feedback never grows —
    # leaving the Regenerate As-Is button locked.
    if cs.get("blueprint_generated") and phase != "refinement":
        cs["phase"] = "refinement"
        phase = "refinement"

    # Upload-discovery override: when the upload flow seeded a blueprint but
    # bucket thresholds are not yet met, route user replies through
    # update_tracker -> response_generator so each turn scores the tracker
    # and asks a dimension-targeted follow-up (same loop as pre-generation
    # chat). Once compute_reimagine_gating clears (all buckets >= 50%), the
    # flag is flipped off and we fall back to the normal phase dispatch.
    if cs.get("upload_discovery_active"):
        if compute_reimagine_gating(cs)["can_reimagine"]:
            cs["upload_discovery_active"] = False
        else:
            return {"route": "continue", "conversation_state": cs}

    if phase == "new":
        return await _extract_intent(state)
    elif phase == "confirmation":
        return await _handle_confirmation(state)
    elif phase == "refinement":
        return await _handle_refinement(state)
    else:
        # gathering (default)
        return await _gather_info(state)
