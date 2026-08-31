"""
LangGraph state, Pydantic contracts, and state utility functions for the chat pipeline.

Combines state definitions (ChatPipelineState, tracker schema) with all
utility functions that operate on conversation-state dicts.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
from typing import Any, Dict, List, Literal, Optional

from django.conf import settings
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ===========================================================================
# Tracker constants
# ===========================================================================

EMPTY_TRACKER: Dict[str, Any] = {
    "intent_pct": 0.0,
    "process_pct": 0.0,
    "dependencies_pct": 0.0,
    "intent_details": {
        "business_goals": 0.0,
        "desired_outcomes": 0.0,
        "stakeholders": 0.0,
    },
    "process_details": {
        "steps": 0.0,
        "actors": 0.0,
        "actions": 0.0,
        "decisions": 0.0,
        "data_flows": 0.0,
        "systems": 0.0,
    },
    "dependencies_details": {
        "upstream_downstream": 0.0,
        "integrations": 0.0,
        "constraints": 0.0,
        "handoffs": 0.0,
    },
}

ALL_DIMENSIONS: List[str] = [
    "business_goals", "desired_outcomes", "stakeholders",
    "steps", "actors", "actions", "decisions", "data_flows", "systems",
    "upstream_downstream", "integrations", "constraints", "handoffs",
]

SCORE_REGRESSION_TOLERANCE: float = 10.0


def new_empty_tracker() -> Dict[str, Any]:
    return copy.deepcopy(EMPTY_TRACKER)


# ===========================================================================
# Structured output schemas
# ===========================================================================


class ConversationAnalysis(BaseModel):
    intent: Literal["greeting", "end_signal", "generate_response"] = Field(
        description=(
            "Classify the user's latest message: "
            "'greeting' if it's a hello/thanks/help request with no process content, "
            "'end_signal' if the user indicates they are done, "
            "'generate_response' for normal conversation."
        ),
    )
    greeting_response: Optional[str] = Field(default=None)
    objective_description: Optional[str] = Field(default=None)
    detected_domain: Optional[str] = Field(default=None)


# ===========================================================================
# Completion status model
# ===========================================================================


class CompletionStatus(BaseModel):
    can_generate: bool = False
    blocking_reason: Optional[str] = None
    can_reimagine: bool = False
    reimagine_blocking_reason: Optional[str] = None
    upload_discovery_active: bool = False
    completion_percentage: float = 0.0
    tracker: Dict[str, Any] = Field(default_factory=new_empty_tracker)
    phase: str = "new"
    turn_count: int = 0
    generation_label: str = ""
    summary_shown: bool = False


# ===========================================================================
# LangGraph shared state
# ===========================================================================


class ChatPipelineState(BaseModel):
    # --- inputs ---
    message: str = ""
    domain: str = ""
    user_id: str = ""
    conversation_history: List[Dict[str, str]] = Field(default_factory=list)
    force_generate: bool = False
    initial_conversation_state: Optional[Dict[str, Any]] = None
    audit_id: str = ""

    # --- input_node output ---
    conversation_state: Dict[str, Any] = Field(default_factory=dict)
    route: str = ""

    # --- tracker fields ---
    phase: str = "new"
    tracker: Dict[str, Any] = Field(default_factory=new_empty_tracker)
    completion_percentage: float = 0.0
    dimensions_asked: List[str] = Field(default_factory=list)
    process_description: str = ""
    process_name: str = ""
    intent: str = ""
    elements: Dict[str, Any] = Field(default_factory=dict)

    # --- blueprint_generator output ---
    draft_blueprint: Optional[Dict[str, Any]] = None

    # --- response output ---
    response_text: str = ""

    # --- output_node output ---
    final_output: Dict[str, Any] = Field(default_factory=dict)

    # --- error tracking ---
    error: Optional[str] = None


# ===========================================================================
# State factory
# ===========================================================================


def init_conversation_state(domain: str = "") -> Dict[str, Any]:
    return {
        "phase": "new",
        "tracker": new_empty_tracker(),
        "completion_percentage": 0.0,
        "dimensions_asked": [],
        "process_description": "",
        "process_name": "",
        "intent": "",
        "elements": {},
        "domain": domain,
        "turn_count": 0,
        "current_blueprint": None,
        "blueprint_generated": False,
        "summary_shown": False,
        "blueprint_snapshots": [],
        "refinement_feedback": [],
        "applied_refinement_history": [],
        "last_refinement_class": None,
        "clarify_question": None,
    }


# ===========================================================================
# Legacy state migration
# ===========================================================================


def migrate_legacy_state(cs: Dict[str, Any]) -> Dict[str, Any]:
    fresh = init_conversation_state(domain=cs.get("domain", ""))

    bss_dims = cs.get("bss_dimensions", {})
    if bss_dims:
        tracker = fresh["tracker"]
        if bss_dims.get("objective"):
            tracker["intent_details"]["business_goals"] = 75.0
        if bss_dims.get("core_steps"):
            tracker["process_details"]["steps"] = 75.0
        if bss_dims.get("actors_roles"):
            tracker["process_details"]["actors"] = 75.0
        if bss_dims.get("process_boundary"):
            tracker["dependencies_details"]["upstream_downstream"] = 75.0
        if bss_dims.get("systems_tools"):
            tracker["process_details"]["systems"] = 75.0
        _recompute_phase_averages(tracker)
        fresh["tracker"] = tracker
        fresh["completion_percentage"] = _compute_overall(tracker)

    for key in (
        "turn_count", "summary_shown", "current_blueprint",
        "blueprint_generated", "blueprint_snapshots",
        "process_description", "process_name", "intent", "elements",
        "dimensions_asked", "refinement_feedback",
        "applied_refinement_history", "last_refinement_class", "clarify_question",
    ):
        if key in cs:
            fresh[key] = cs[key]

    return fresh


# ===========================================================================
# Tracker math helpers
# ===========================================================================


def _phase_avg(scores: Dict[str, float]) -> float:
    if not scores:
        return 0.0
    vals = [min(max(float(v), 0), 100) for v in scores.values()]
    return round(sum(vals) / len(vals), 1)


def _recompute_phase_averages(tracker: Dict[str, Any]) -> None:
    tracker["intent_pct"] = _phase_avg(tracker.get("intent_details", {}))
    tracker["process_pct"] = _phase_avg(tracker.get("process_details", {}))
    tracker["dependencies_pct"] = _phase_avg(tracker.get("dependencies_details", {}))


def _compute_overall(tracker: Dict[str, Any]) -> float:
    return round(
        0.25 * tracker.get("intent_pct", 0)
        + 0.50 * tracker.get("process_pct", 0)
        + 0.25 * tracker.get("dependencies_pct", 0),
        1,
    )


# ===========================================================================
# Generation gating
# ===========================================================================


def compute_generation_gating(cs: Dict[str, Any]) -> Dict[str, Any]:
    tracker = cs.get("tracker", {})
    intent = tracker.get("intent_pct", 0)
    process = tracker.get("process_pct", 0)
    deps = tracker.get("dependencies_pct", 0)

    sections_above_50 = intent >= 50 and process >= 50 and deps >= 50

    if not sections_above_50:
        all_scores: Dict[str, float] = {}
        all_scores.update(tracker.get("intent_details", {}))
        all_scores.update(tracker.get("process_details", {}))
        all_scores.update(tracker.get("dependencies_details", {}))

        low_dims = sorted(
            [(d, s) for d, s in all_scores.items() if s < 50],
            key=lambda x: x[1],
        )[:5]
        names = [d.replace("_", " ") for d, _ in low_dims]

        return {
            "can_generate": False,
            "blocking_reason": f"Need more info on: {', '.join(names)}" if names else "Need more details",
        }

    return {"can_generate": True, "blocking_reason": None}


def compute_reimagine_gating(cs: Dict[str, Any]) -> Dict[str, Any]:
    """Same 50%-per-bucket threshold, named so the upload/post-generation flow
    can gate the Reimagine button without overloading can_generate semantics
    on the client.

    The ``reimagine_forced`` override (set by the "Reimagine now with current
    details" escape hatch in views.py) unlocks reimagine regardless of
    bucket percentages. This is reimagine-only — generation gating is
    unaffected.
    """
    if cs.get("reimagine_forced"):
        return {"can_reimagine": True, "reimagine_blocking_reason": None}

    gen = compute_generation_gating(cs)
    return {
        "can_reimagine": gen["can_generate"],
        "reimagine_blocking_reason": gen.get("blocking_reason"),
    }


# ===========================================================================
# Completion status
# ===========================================================================


def get_completion_status(cs: Dict[str, Any]) -> CompletionStatus:
    tracker = cs.get("tracker", new_empty_tracker())
    completion_pct = cs.get("completion_percentage", 0.0)
    phase = cs.get("phase", "new")
    turn = cs.get("turn_count", 0)

    gating = compute_generation_gating(cs)
    can_gen = gating["can_generate"]
    reimagine = compute_reimagine_gating(cs)

    gen_label = "Generate Process Map" if can_gen else ""

    return CompletionStatus(
        can_generate=can_gen,
        blocking_reason=gating.get("blocking_reason"),
        can_reimagine=reimagine["can_reimagine"],
        reimagine_blocking_reason=reimagine.get("reimagine_blocking_reason"),
        upload_discovery_active=bool(cs.get("upload_discovery_active", False)),
        completion_percentage=completion_pct,
        tracker=tracker,
        phase=phase,
        turn_count=turn,
        generation_label=gen_label,
        summary_shown=cs.get("summary_shown", False),
    )


# ===========================================================================
# Blueprint snapshot helpers
# ===========================================================================


def _blueprint_hash(blueprint: Dict[str, Any]) -> str:
    """Stable content hash of a blueprint, for snapshot dedup."""
    return hashlib.md5(
        json.dumps(blueprint, sort_keys=True, default=str).encode(),
        usedforsecurity=False,
    ).hexdigest()


def save_snapshot(cs: Dict[str, Any], blueprint: Dict[str, Any]) -> None:
    snaps = list(cs.get("blueprint_snapshots") or [])
    # Skip the append when the new blueprint is byte-for-byte identical to the
    # last snapshot — identical regenerations were being stored twice, churning
    # the 10-slot ring buffer and silently evicting genuinely-distinct history.
    if snaps and _blueprint_hash(snaps[-1]) == _blueprint_hash(blueprint):
        return
    snaps = [*snaps, blueprint]
    if len(snaps) > 10:
        snaps = snaps[-10:]
    cs["blueprint_snapshots"] = snaps


def pop_last_snapshot(cs: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Pop the most recent snapshot off the stack (for failed regenerate)."""
    snaps = list(cs.get("blueprint_snapshots") or [])
    if snaps:
        popped = snaps[-1]
        cs["blueprint_snapshots"] = snaps[:-1]
        return popped
    return None


def undo_last_tool_edit(cs: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Undo the most recent tool edit by discarding the latest snapshot and
    returning the now-current (previous) snapshot.

    Unlike ``pop_last_snapshot`` (used by the failed-regenerate path), this
    only pops when more than one snapshot remains, so the original baseline
    blueprint is never removed — an undo with a single snapshot is a no-op.
    """
    snaps = list(cs.get("blueprint_snapshots") or [])
    if len(snaps) > 1:
        snaps = snaps[:-1]
        cs["blueprint_snapshots"] = snaps
        return snaps[-1]
    return None


# ===========================================================================
# Refinement feedback helpers
# ===========================================================================

_REFINEMENT_HISTORY_CAP = getattr(settings, "PLANNER_REFINEMENT_HISTORY_CAP", 50)


def append_refinement_feedback(
    cs: Dict[str, Any],
    user_message: str,
    intent_summary: str,
    delta_type: str,
) -> None:
    entries = list(cs.get("refinement_feedback") or [])
    new_entry = {
        "turn": cs.get("turn_count", 0),
        "user_message": user_message,
        "intent_summary": intent_summary,
        "type": delta_type or "general",
    }
    pending = [*entries, new_entry]
    if len(pending) > _REFINEMENT_HISTORY_CAP:
        logger.warning(
            "refinement_feedback cap (%d) reached at turn=%s — discarding %d "
            "oldest entr(ies); audit trail is lossy",
            _REFINEMENT_HISTORY_CAP,
            cs.get("turn_count", 0),
            len(pending) - _REFINEMENT_HISTORY_CAP,
        )
        pending = pending[-_REFINEMENT_HISTORY_CAP:]
    cs["refinement_feedback"] = pending


def archive_and_clear_refinement_feedback(cs: Dict[str, Any]) -> None:
    pending = list(cs.get("refinement_feedback") or [])
    if not pending:
        return
    history = [*(cs.get("applied_refinement_history") or []), *pending]
    if len(history) > _REFINEMENT_HISTORY_CAP:
        logger.warning(
            "applied_refinement_history cap (%d) reached — discarding %d oldest "
            "entr(ies); audit trail is lossy",
            _REFINEMENT_HISTORY_CAP,
            len(history) - _REFINEMENT_HISTORY_CAP,
        )
        history = history[-_REFINEMENT_HISTORY_CAP:]
    cs["applied_refinement_history"] = history
    cs["refinement_feedback"] = []


# ===========================================================================
# Prompt-formatting helpers
# ===========================================================================


def escape_braces(text: str) -> str:
    return text.replace("{", "{{").replace("}", "}}")


_TRANSCRIPT_MAX_TURNS = 20
_TRANSCRIPT_MAX_CHARS = 32000


def format_transcript(
    conversation_history: List[Dict[str, str]],
    empty_label: str = "(No prior conversation)",
    max_turns: int = _TRANSCRIPT_MAX_TURNS,
    max_tokens: int = _TRANSCRIPT_MAX_CHARS // 4,
) -> str:
    if not conversation_history:
        return empty_label

    total = len(conversation_history)
    keep = conversation_history[-max_turns:] if total > max_turns else list(conversation_history)
    dropped_count = total - len(keep)

    def _render(msgs: List[Dict[str, str]]) -> List[str]:
        lines: List[str] = []
        for msg in msgs:
            if not isinstance(msg, dict):
                continue
            role = msg.get("role", "user").upper()
            content = escape_braces(msg.get("content", ""))
            lines.append(f"{role}: {content}")
        return lines

    lines = _render(keep)
    rendered = "\n".join(lines)

    while len(rendered) // 4 > max_tokens and len(lines) > 1:
        keep = keep[1:]
        dropped_count += 1
        lines = _render(keep)
        rendered = "\n".join(lines)

    if dropped_count > 0:
        rendered = (
            f"[... {dropped_count} earlier turn(s) omitted ...]\n{rendered}"
        )
    return rendered
