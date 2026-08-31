"""
Tracker Node — LLM-scored 14 sub-dimension tracker with regression guard.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.messages import SystemMessage

from planner.services.llm import ainvoke_llm, build_chat_llm, extract_json_from_llm_response
from planner.services.chat_graph.prompts import TRACKER_SCORING_PROMPT
from planner.services.chat_graph.state import (
    SCORE_REGRESSION_TOLERANCE,
    ChatPipelineState,
    _compute_overall,
    _recompute_phase_averages,
    compute_reimagine_gating,
    escape_braces,
    format_transcript,
    new_empty_tracker,
)

logger = logging.getLogger(__name__)


def _clamp(value: float) -> float:
    return min(max(float(value), 0.0), 100.0)


def _apply_regression_guard(
    old_tracker: Dict[str, Any],
    new_tracker: Dict[str, Any],
    tolerance: float = SCORE_REGRESSION_TOLERANCE,
) -> Dict[str, Any]:
    # INTENTIONAL ANTI-BACKSLIDE GUARD (do NOT remove without product sign-off):
    # Scores may rise freely but may only DROP by at most `tolerance`
    # (SCORE_REGRESSION_TOLERANCE, 10 points) per turn. This stops the LLM from
    # forgetting captured information on a later turn and resetting progress
    # meters the user already earned. The asymmetry is deliberate; it biases the
    # tracker upward, which is the desired UX (progress should feel sticky).
    for section_key in ("intent_details", "process_details", "dependencies_details"):
        old_section = old_tracker.get(section_key, {})
        new_section = new_tracker.get(section_key, {})
        for dim, old_val in old_section.items():
            new_val = new_section.get(dim, 0.0)
            floor = max(float(old_val) - tolerance, 0.0)
            new_section[dim] = _clamp(max(floor, new_val))
        new_tracker[section_key] = new_section
    return new_tracker


def _parse_tracker_json(raw: str) -> Dict[str, Any] | None:
    data = extract_json_from_llm_response(raw)
    if data is None:
        return None

    intent = data.get("intent", {})
    process = data.get("process", {})
    dependencies = data.get("dependencies", {})

    tracker = new_empty_tracker()
    tracker["intent_details"] = {
        "business_goals": _clamp(intent.get("business_goals", 0)),
        "desired_outcomes": _clamp(intent.get("desired_outcomes", 0)),
        "stakeholders": _clamp(intent.get("stakeholders", 0)),
    }
    tracker["process_details"] = {
        "steps": _clamp(process.get("steps", 0)),
        "actors": _clamp(process.get("actors", 0)),
        "actions": _clamp(process.get("actions", 0)),
        "decisions": _clamp(process.get("decisions", 0)),
        "data_flows": _clamp(process.get("data_flows", 0)),
        "systems": _clamp(process.get("systems", 0)),
    }
    tracker["dependencies_details"] = {
        "upstream_downstream": _clamp(dependencies.get("upstream_downstream", 0)),
        "integrations": _clamp(dependencies.get("integrations", 0)),
        "constraints": _clamp(dependencies.get("constraints", 0)),
        "handoffs": _clamp(dependencies.get("handoffs", 0)),
    }
    return tracker


def _blueprint_evidence_block(blueprint: Optional[Dict[str, Any]]) -> str:
    """Compact textual rendering of a blueprint, used as durable evidence
    appended to the scoring transcript. Keeps tokens bounded by listing
    only structural counts plus a small sample of node/edge labels.

    Returns an empty string when there is no blueprint, so callers can
    safely concatenate the result without conditionals.
    """
    if not blueprint or not isinstance(blueprint, dict):
        return ""

    nodes = blueprint.get("nodes") or []
    edges = blueprint.get("edges") or []
    swimlanes = sorted({(n.get("swimlane") or "").strip() for n in nodes if n.get("swimlane")})
    decision_points = [n for n in nodes if n.get("decision_point") or n.get("type") == "decision"]

    node_sample = [
        f"{(n.get('swimlane') or '?')}: {n.get('name') or n.get('label') or n.get('id') or '?'}"
        for n in nodes[:25]
    ]
    decision_sample = [
        n.get("name") or n.get("label") or n.get("id") or "?"
        for n in decision_points[:10]
    ]
    edge_sample = [
        f"{e.get('source')}→{e.get('target')}"
        + (f" [{e.get('label')}]" if e.get('label') else "")
        for e in edges[:25]
    ]

    parts: List[str] = [
        "Source artifacts (uploaded process documents already parsed into a blueprint):",
        f"- Process name: {blueprint.get('name') or 'Imported Process'}",
        f"- Counts: {len(nodes)} steps, {len(edges)} connections, "
        f"{len(swimlanes)} swimlane(s), {len(decision_points)} decision point(s)",
    ]
    if swimlanes:
        parts.append("- Swimlanes (actors / teams): " + ", ".join(swimlanes))
    if node_sample:
        parts.append("- Steps (swimlane: name):")
        parts.extend(f"  * {line}" for line in node_sample)
    if decision_sample:
        parts.append("- Decision points: " + "; ".join(decision_sample))
    if edge_sample:
        parts.append("- Flow edges (source→target):")
        parts.extend(f"  * {line}" for line in edge_sample)

    return "\n".join(parts)


async def score_tracker(
    *,
    conversation_history: List[Dict[str, str]],
    message: str,
    domain: str,
    current_tracker: Dict[str, Any],
    process_description: str = "",
    current_blueprint: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[float]]:
    """Run the tracker scoring LLM and return (tracker, completion_pct).

    Returns ``(None, None)`` if the LLM call fails or returns unparseable
    output, so callers can decide whether to keep the previous tracker or
    fall back to an empty one.

    Applies the regression guard against ``current_tracker`` and recomputes
    the three phase averages plus the weighted completion percentage.

    When ``current_blueprint`` is provided, its structural summary is
    appended to the transcript as durable evidence so the LLM does not
    forget the uploaded artifact between turns.
    """

    transcript = format_transcript(conversation_history)
    evidence = _blueprint_evidence_block(current_blueprint)
    if evidence:
        transcript = f"{transcript}\n\n{escape_braces(evidence)}"

    prompt_text = TRACKER_SCORING_PROMPT.format(
        conversation_transcript=transcript,
        latest_message=escape_braces(message or ""),
        domain=escape_braces(domain) if domain else "Unknown",
        current_tracker=json.dumps(current_tracker, indent=2),
        process_description=escape_braces(process_description) if process_description else "Not yet captured",
    )

    try:
        # Scoring is a measurement task — temperature=0 keeps scores stable
        # turn-to-turn so the regression tolerance does actual work instead
        # of suppressing model noise.
        llm = build_chat_llm(
            node_name="chat.tracker_scoring",
            max_tokens=1024,
            timeout=30,
            temperature=0,
        )
        response = await ainvoke_llm(llm, [SystemMessage(content=prompt_text)])
        raw_text = response.content if hasattr(response, "content") else str(response)

        parsed = _parse_tracker_json(raw_text)
        if parsed is None:
            logger.warning("Tracker JSON parse failed")
            return None, None

        guarded = _apply_regression_guard(current_tracker, parsed)
        _recompute_phase_averages(guarded)
        completion_pct = _compute_overall(guarded)
        return guarded, completion_pct

    except Exception:
        logger.exception("Tracker LLM call failed")
        return None, None


async def update_tracker(state: ChatPipelineState) -> Dict[str, Any]:
    """LangGraph node: score 14 sub-dimensions and update tracker."""

    cs = state.conversation_state
    old_tracker = cs.get("tracker", new_empty_tracker())
    conversation_history = state.conversation_history or []
    message = state.message or ""
    domain = state.domain or ""
    process_desc = cs.get("process_description", "")
    current_blueprint = cs.get("current_blueprint")

    guarded, completion_pct = await score_tracker(
        conversation_history=conversation_history,
        message=message,
        domain=domain,
        current_tracker=old_tracker,
        process_description=process_desc,
        current_blueprint=current_blueprint,
    )

    if guarded is None or completion_pct is None:
        # Preserve previous tracker on failure — matches prior behavior.
        return {"conversation_state": cs}

    cs["tracker"] = guarded
    cs["completion_percentage"] = completion_pct

    # Clear upload-discovery flag the moment buckets cross threshold so the
    # next turn falls back to normal refinement chat and the Reimagine button
    # unlocks on the client.
    if cs.get("upload_discovery_active") and compute_reimagine_gating(cs)["can_reimagine"]:
        cs["upload_discovery_active"] = False

    logger.info(
        "Tracker updated: intent=%.1f process=%.1f deps=%.1f overall=%.1f",
        guarded["intent_pct"],
        guarded["process_pct"],
        guarded["dependencies_pct"],
        completion_pct,
    )

    return {
        "tracker": guarded,
        "completion_percentage": completion_pct,
        "conversation_state": cs,
    }
