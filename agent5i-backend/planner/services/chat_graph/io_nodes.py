"""
IO Nodes — input state hydration and output response assembly.
No LLM calls. These are the bookend nodes of the chat pipeline.
"""

from __future__ import annotations

import uuid
from typing import Any, Dict

import logging

from planner.services.chat_graph.state import (
    ChatPipelineState,
    CompletionStatus,
    compute_generation_gating,
    compute_reimagine_gating,
    get_completion_status,
    init_conversation_state,
    migrate_legacy_state,
    new_empty_tracker,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Input Node
# ---------------------------------------------------------------------------


async def input_node(state: ChatPipelineState) -> Dict[str, Any]:
    domain = state.domain
    force_generate = state.force_generate
    conversation_history = state.conversation_history or []
    initial_state_dict = state.initial_conversation_state

    audit_id = str(uuid.uuid4())

    if initial_state_dict:
        cs = dict(initial_state_dict)
        if "probing_depth" in cs or "bss_dimensions" in cs:
            cs = migrate_legacy_state(cs)
    else:
        cs = init_conversation_state(domain)

    if conversation_history:
        user_msg_count = sum(
            1 for m in conversation_history
            if isinstance(m, dict) and m.get("role") == "user"
        )
        cs["turn_count"] = user_msg_count
    else:
        cs["turn_count"] = cs.get("turn_count", 0)

    route = "force_generate" if force_generate else "default"

    tracker = cs.get("tracker", new_empty_tracker())
    phase = cs.get("phase", "new")
    completion_pct = cs.get("completion_percentage", 0.0)
    dimensions_asked = cs.get("dimensions_asked", [])

    return {
        "conversation_state": cs,
        "route": route,
        "audit_id": audit_id,
        "domain": cs.get("domain", domain),
        "force_generate": force_generate,
        "phase": phase,
        "tracker": tracker,
        "completion_percentage": completion_pct,
        "dimensions_asked": dimensions_asked,
        "process_description": cs.get("process_description", ""),
        "process_name": cs.get("process_name", ""),
        "intent": cs.get("intent", ""),
        "elements": cs.get("elements", {}),
    }


# ---------------------------------------------------------------------------
# Output Node
# ---------------------------------------------------------------------------


def _build_stats(cs: Dict[str, Any], gating: Dict[str, Any]) -> Dict[str, Any]:
    status = get_completion_status(cs)
    tracker = cs.get("tracker", {})
    # refinement_feedback is the FIFO of captured changes the user wants
    # applied on the next "Regenerate As-Is". The frontend enables the
    # Regenerate button from refinement_feedback_count > 0 — dropping this
    # field (as the initial migration did) leaves Regenerate locked even
    # after changes are captured. Reimagine ("Enhance the process map") is the
    # only tracker-gated control (can_reimagine).
    refinement_pending = cs.get("refinement_feedback", []) or []
    reimagine = compute_reimagine_gating(cs)
    return {
        "completion_percentage": status.completion_percentage,
        "can_generate": status.can_generate,
        "blocking_reason": status.blocking_reason,
        "can_reimagine": status.can_reimagine,
        "reimagine_blocking_reason": reimagine.get("reimagine_blocking_reason"),
        "upload_discovery_active": bool(cs.get("upload_discovery_active", False)),
        "phase": status.phase,
        "turn_count": status.turn_count,
        "generation_label": status.generation_label,
        "summary_shown": cs.get("summary_shown", False),
        # Per-bucket tracker surface for the completion meter.
        "intent_pct": tracker.get("intent_pct", 0),
        "process_pct": tracker.get("process_pct", 0),
        "dependencies_pct": tracker.get("dependencies_pct", 0),
        "intent_details": tracker.get("intent_details", {}),
        "process_details": tracker.get("process_details", {}),
        "dependencies_details": tracker.get("dependencies_details", {}),
        # Refinement chat surface (post-generation) — drives the Regenerate
        # As-Is button and the refinement pill in the UI.
        "refinement_feedback_count": len(refinement_pending),
        "last_refinement_class": cs.get("last_refinement_class"),
    }


async def output_node(state: ChatPipelineState) -> Dict[str, Any]:
    """Assemble the final_output dict."""
    audit_id = state.audit_id or ""
    domain = state.domain
    cs = state.conversation_state
    route = state.route or "default"

    cs.setdefault("tracker", state.tracker or {})
    cs.setdefault("completion_percentage", state.completion_percentage or 0.0)
    cs.setdefault("dimensions_asked", state.dimensions_asked or [])
    cs.setdefault("phase", state.phase or "new")
    cs.setdefault("process_description", state.process_description or "")
    cs.setdefault("process_name", state.process_name or "")
    cs.setdefault("intent", state.intent or "")
    cs.setdefault("elements", state.elements or {})

    # Persist gating flags into conversation_state so the next conversation-
    # detail load (which returns conversation_state verbatim) drives the
    # Enhance / Regenerate buttons without recomputation on the client. Mirrors
    # the OLD output_node._refresh_completion. Without this, the persisted state
    # carries no can_reimagine value and the client may leave Enhance enabled
    # even when the buckets are below the 50% gate.
    _reimagine = compute_reimagine_gating(cs)
    _gen = compute_generation_gating(cs)
    cs["can_generate"] = _gen["can_generate"]
    cs["blocking_reason"] = _gen.get("blocking_reason")
    cs["can_reimagine"] = _reimagine["can_reimagine"]
    cs["reimagine_blocking_reason"] = _reimagine.get("reimagine_blocking_reason")

    gating = compute_generation_gating(cs)
    is_generation_route = route in {"generate", "force_generate"}

    if is_generation_route:
        bp_dict = state.draft_blueprint
        blueprint_dict = None
        if bp_dict and bp_dict.get("nodes"):
            domain_label = domain.replace("_", " ").title() if domain else "Unknown"
            blueprint_dict = {
                "id": f"bp_{audit_id[:8]}" if audit_id else "bp_gen",
                "name": f"{domain_label} Process",
                **bp_dict,
                "compliance": [],
            }

        # Delta-regen kept the existing blueprint because the LLM returned
        # empty — surface a "couldn't apply your changes" message instead of
        # the from-scratch "not enough detail" copy, which is misleading
        # when the user already has a working map.
        kept_existing = (
            blueprint_dict is not None
            and isinstance(bp_dict, dict)
            and (bp_dict.get("meta") or {}).get("reason")
            == "llm_failed_kept_existing_blueprint"
        )
        if kept_existing:
            response_text = (
                "I wasn't able to apply your changes to the process map this "
                "time — your existing map is unchanged. Please try rephrasing "
                "the change (e.g. name the specific step) and click "
                "Regenerate again."
            )
            return {
                "final_output": {
                    "audit_id": audit_id,
                    "domain": domain,
                    "blueprint": blueprint_dict,
                    "messages": [{"role": "assistant", "content": response_text}],
                    "stats": _build_stats(cs, gating),
                    "conversation_state": cs,
                }
            }

        if blueprint_dict is None:
            response_text = (
                "I couldn't generate a usable process map from the current "
                "conversation. Please add a little more process detail and try "
                "again."
            )
            return {
                "final_output": {
                    "audit_id": audit_id,
                    "domain": domain,
                    "blueprint": None,
                    "messages": [{"role": "assistant", "content": response_text}],
                    "stats": _build_stats(cs, gating),
                    "conversation_state": cs,
                }
            }

        # Detect first generation vs. regeneration by whether the conversation
        # was already in refinement phase before this run.
        is_regeneration = cs.get("blueprint_generated") is True

        cs["current_blueprint"] = bp_dict
        cs["blueprint_generated"] = True
        # Move into refinement phase post-generation so subsequent chat
        # turns are classified as feedback. Clear any one-shot clarify
        # question carried over from earlier turns.
        cs["phase"] = "refinement"
        cs["clarify_question"] = None
        # The acknowledgement we're emitting is itself an assistant turn,
        # not a refinement classification — reset so the UI doesn't show
        # a stale pill.
        cs["last_refinement_class"] = None

        intent_text = cs.get("intent", "your process")
        # Don't promise the Enhance button when the bucket gate is still
        # locked — the UI shows it as disabled, and the contradiction confuses
        # users. Recompute live from the tracker.
        can_reimagine_now = compute_reimagine_gating(cs)["can_reimagine"]
        if is_regeneration:
            if can_reimagine_now:
                response_text = (
                    "I've regenerated the As-Is process map with your feedback "
                    "applied.\n\nKeep chatting if you'd like more changes, or "
                    'click "Enhance the process map" when you\'re ready.'
                )
            else:
                response_text = (
                    "I've regenerated the As-Is process map with your feedback "
                    "applied.\n\nI still need a bit more context on intent, "
                    "process, and dependencies before we can reimagine it — "
                    "keep answering and the Enhance button will unlock "
                    "automatically."
                )
        else:
            if can_reimagine_now:
                response_text = (
                    f"I've captured your process map for {intent_text}!\n\n"
                    'Click "Enhance the process map" to enhance it with '
                    "agent + tool-driven workflows."
                )
            else:
                response_text = (
                    f"I've captured your process map for {intent_text}!\n\n"
                    "Before we reimagine it, I need a bit more context on "
                    "intent, process, and dependencies. Keep chatting and the "
                    "Enhance button will unlock once each tracker reaches 50%."
                )

        return {
            "final_output": {
                "audit_id": audit_id,
                "domain": domain,
                "blueprint": blueprint_dict,
                "messages": [{"role": "assistant", "content": response_text}],
                "stats": _build_stats(cs, gating),
                "conversation_state": cs,
            }
        }

    # Normal conversation path
    response_text = state.response_text or ""

    return {
        "final_output": {
            "audit_id": audit_id,
            "domain": domain,
            "blueprint": None,
            "messages": [{"role": "assistant", "content": response_text}] if response_text else [],
            "stats": _build_stats(cs, gating),
            "conversation_state": cs,
        }
    }
