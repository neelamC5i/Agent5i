"""
Blueprint Generator Node — LLM call to produce a process map from conversation.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Optional, Set

from langchain_core.messages import SystemMessage
from pydantic import BaseModel, ConfigDict

from planner.services.llm import ainvoke_llm, build_chat_llm, _is_retryable_llm_error
from planner.services.chat_graph.prompts import BLUEPRINT_GENERATOR_PROMPT
from planner.services.chat_graph.state import (
    ChatPipelineState,
    archive_and_clear_refinement_feedback,
    escape_braces,
    format_transcript,
    save_snapshot,
)

logger = logging.getLogger(__name__)


class BlueprintNode(BaseModel):
    id: str
    name: Optional[str] = None
    label: Optional[str] = None
    description: Optional[str] = None
    type: Optional[str] = "task"
    swimlane: Optional[str] = None
    decision_point: Optional[bool] = False
    model_config = ConfigDict(extra="allow")


class BlueprintEdge(BaseModel):
    source: str
    target: str
    label: Optional[str] = None
    model_config = ConfigDict(extra="allow")


class BlueprintDraft(BaseModel):
    nodes: List[BlueprintNode] = []
    edges: List[BlueprintEdge] = []
    model_config = ConfigDict(extra="allow")


def _verify_and_fix_edges(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Deterministic edge repair — remove dangling refs, ensure connectivity."""
    node_ids: Set[str] = {n["id"] for n in nodes if n.get("id")}

    valid_edges = [
        e for e in edges
        if e.get("source") in node_ids and e.get("target") in node_ids
    ]

    targets = {e["target"] for e in valid_edges}
    sources = {e["source"] for e in valid_edges}

    # Only connect nodes that are COMPLETELY isolated (neither a source nor a
    # target of any valid edge). A node missing only an incoming edge is a
    # legitimate start node; a node missing only an outgoing edge is a
    # legitimate end node — chaining those by sorted-ID order produced
    # semantically backwards edges whenever the IDs were not already in flow
    # order. We chain the isolated nodes to each other rather than to arbitrary
    # ID-neighbours, so we never inject an edge against an intentional terminus.
    sorted_nodes = sorted(
        [n for n in nodes if n.get("id")],
        key=lambda n: n.get("id", ""),
    )
    isolated = [
        n for n in sorted_nodes
        if n["id"] not in targets and n["id"] not in sources
    ]
    for i in range(1, len(isolated)):
        prev_id = isolated[i - 1]["id"]
        nid = isolated[i]["id"]
        valid_edges.append({"source": prev_id, "target": nid, "label": "next"})

    seen: Set[tuple] = set()
    deduped: List[Dict[str, Any]] = []
    for e in valid_edges:
        key = (e.get("source", ""), e.get("target", ""), e.get("label", ""))
        if key not in seen:
            seen.add(key)
            deduped.append(e)
    return deduped


def _is_empty(value: Any) -> bool:
    """True when a value is effectively absent."""
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    if isinstance(value, (list, dict)) and not value:
        return True
    return False


def _merge_unchanged_node_fields(
    new_nodes: List[Dict[str, Any]],
    prev_nodes: List[Dict[str, Any]],
) -> None:
    """Restore empty/default fields on new nodes from previous version.

    In delta regen we ask the LLM to emit unchanged nodes as id-only, which
    model_dump() fills with schema defaults. Without restoring, an unchanged
    decision/start/end node would be silently downgraded to a plain task.
    """
    prev_map: Dict[str, Dict[str, Any]] = {
        n["id"]: n for n in prev_nodes if n.get("id")
    }
    for restored in new_nodes:
        nid = restored.get("id")
        if not nid or nid not in prev_map:
            continue
        prev = prev_map[nid]

        # Restore empty fields from previous version
        for field in ("name", "label", "description", "swimlane"):
            if _is_empty(restored.get(field)) and not _is_empty(prev.get(field)):
                restored[field] = prev[field]

        # ``type`` and ``decision_point`` carry non-empty schema defaults
        # ("task" / False), so the generic empty-field restore above won't
        # catch them. Restore the previous value whenever the new value is
        # the schema default and the previous value was non-default.
        prev_type = prev.get("type")
        new_type = restored.get("type")
        new_type_is_default = (
            not isinstance(new_type, str) or new_type.strip().lower() == "task"
        )
        if (
            isinstance(prev_type, str)
            and prev_type.strip()
            and prev_type.strip().lower() != "task"
            and new_type_is_default
        ):
            restored["type"] = prev_type

        if not restored.get("decision_point") and prev.get("decision_point"):
            restored["decision_point"] = prev["decision_point"]

        # Label falls back to name if both empty after restore
        if _is_empty(restored.get("label")) and not _is_empty(restored.get("name")):
            restored["label"] = restored["name"]


def _build_fallback(state: ChatPipelineState) -> Dict[str, Any]:
    """Build a minimal sequential blueprint from conversation_state elements.

    Used when every LLM attempt fails on a *fresh* generation, so the user gets
    a best-effort map derived from the extracted steps instead of an empty
    diagram. Ports backend/services/chat_graph/nodes/blueprint_generator.py.
    """
    cs = state.conversation_state or {}
    elements = cs.get("elements", {}) or {}
    steps = elements.get("steps", []) or []

    if not steps:
        return {"nodes": [], "edges": []}

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    for i, step in enumerate(steps):
        node_id = f"step_{i + 1:03d}"
        if isinstance(step, dict):
            name = step.get("name", f"Step {i + 1}")
            desc = step.get("description", name)
        else:
            name = str(step)[:60] if step else f"Step {i + 1}"
            desc = str(step) if step else name
        nodes.append({
            "id": node_id,
            "name": name,
            "description": desc,
            "type": "task",
            "swimlane": "Operations",
            "decision_point": False,
        })
        if i > 0:
            prev_id = f"step_{i:03d}"
            edges.append({"source": prev_id, "target": node_id, "label": "next"})

    return {"nodes": nodes, "edges": edges}


async def blueprint_generator(state: ChatPipelineState) -> Dict[str, Any]:
    """LangGraph node: generate a process map blueprint from conversation."""
    cs = state.conversation_state
    conversation_history = state.conversation_history or []
    domain = state.domain or ""

    transcript = format_transcript(conversation_history)

    # Build existing blueprint section for delta regeneration
    existing_blueprint = cs.get("current_blueprint")
    existing_section = ""
    if existing_blueprint and isinstance(existing_blueprint, dict) and existing_blueprint.get("nodes"):
        existing_section = (
            f"\n\nEXISTING BLUEPRINT (apply deltas to this — preserve unchanged node IDs):\n"
            f"{escape_braces(json.dumps(existing_blueprint, indent=2))}\n"
        )

    # Build refinement section
    refinement_feedback = cs.get("refinement_feedback", [])
    refinement_section = ""
    if refinement_feedback:
        lines = []
        for i, entry in enumerate(refinement_feedback, 1):
            lines.append(f"{i}. [{entry.get('type','general')}] {entry.get('intent_summary','')}")
        refinement_section = (
            f"\n\nUSER REQUESTED CHANGES (apply ALL of these):\n"
            f"{escape_braces(chr(10).join(lines))}\n"
        )

    prompt_text = BLUEPRINT_GENERATOR_PROMPT.format(
        conversation_transcript=transcript,
        domain=escape_braces(domain) if domain else "Unknown",
        existing_blueprint_section=existing_section,
        refinement_section=refinement_section,
    )

    # Determine if this is a delta regeneration (existing map + refinement deltas)
    is_delta_regen = bool(
        existing_blueprint
        and isinstance(existing_blueprint, dict)
        and existing_blueprint.get("nodes")
        and refinement_feedback
    )

    # True only when the LLM produced a usable draft. On the delta-regen
    # failure path we preserve the existing blueprint (which has nodes), so a
    # plain ``nodes`` truthiness check can't distinguish success from failure —
    # we must NOT archive the pending refinement deltas when regen failed, or
    # the Regenerate button drops from 'pending' to disabled and the user can't
    # retry as the "couldn't apply your changes" message instructs.
    regen_succeeded = False
    # ``preserved_existing`` marks the delta-regen path where the LLM produced
    # nothing but we kept the user's current map — a valid (non-fallback)
    # outcome that must NOT trigger the conversation-state fallback below.
    preserved_existing = False
    draft_dict: Optional[Dict[str, Any]] = None

    _MAX_ATTEMPTS = 3
    for _attempt in range(_MAX_ATTEMPTS):
        try:
            llm = build_chat_llm(
                node_name="chat.blueprint_generator",
                max_tokens=16000,
                timeout=120,
            )
            structured_llm = llm.with_structured_output(BlueprintDraft, method="function_calling")
            draft: BlueprintDraft = await ainvoke_llm(
                structured_llm,
                [SystemMessage(content=prompt_text)],
                base_llm=llm,
            )
            draft_dict = draft.model_dump()

            nodes = draft_dict.get("nodes", [])
            edges = draft_dict.get("edges", [])

            if nodes:
                edges = _verify_and_fix_edges(nodes, edges)
                draft_dict["edges"] = edges

                # Merge back unchanged fields from existing blueprint nodes
                if existing_blueprint and existing_blueprint.get("nodes"):
                    _merge_unchanged_node_fields(draft_dict["nodes"], existing_blueprint["nodes"])

                # Save snapshot and update conversation state
                if existing_blueprint:
                    save_snapshot(cs, existing_blueprint)
                cs["current_blueprint"] = draft_dict
                cs["blueprint_generated"] = True
                cs["phase"] = "refinement"
                regen_succeeded = True
            elif is_delta_regen and existing_blueprint.get("nodes"):
                # Delta regen against an existing map: do NOT wipe the user's
                # blueprint — preserve the existing one.
                draft_dict = existing_blueprint
                preserved_existing = True
            break  # LLM call succeeded — exit retry loop

        except Exception as _exc:
            if _attempt < _MAX_ATTEMPTS - 1 and _is_retryable_llm_error(_exc):
                _wait = 2.0 ** _attempt  # 1 s, then 2 s
                logger.warning(
                    "Blueprint generation attempt %d/%d failed (%s); retrying in %.0fs",
                    _attempt + 1, _MAX_ATTEMPTS, type(_exc).__name__, _wait,
                )
                await asyncio.sleep(_wait)
                continue
            logger.exception("Blueprint generation LLM call failed")
            draft_dict = None
            break

    # Recovery: the LLM raised, or returned no usable nodes on a fresh
    # generation. Build a best-effort map from the extracted conversation steps
    # so the user gets *something* instead of an empty diagram. Mirrors
    # backend/services/chat_graph/nodes/blueprint_generator.py.
    if not regen_succeeded and not preserved_existing:
        if is_delta_regen and existing_blueprint and existing_blueprint.get("nodes"):
            # Keep the user's existing map and keep the pending deltas so the
            # 'pending' Regenerate button lets them retry.
            logger.warning("Blueprint regen failed; preserving existing blueprint")
            draft_dict = dict(existing_blueprint)
            meta = draft_dict.setdefault("meta", {})
            meta["fallback_used"] = True
            meta["reason"] = "llm_failed_kept_existing_blueprint"
        else:
            logger.warning(
                "Blueprint generation failed; using conversation-state fallback"
            )
            draft_dict = _build_fallback(state)
            meta = draft_dict.setdefault("meta", {})
            meta["fallback_used"] = True
            meta["reason"] = (
                "no_steps_extracted"
                if not draft_dict.get("nodes")
                else "llm_failed_used_steps_fallback"
            )

    if is_delta_regen and regen_succeeded:
        # Successful delta regeneration — archive captured deltas so the
        # next click doesn't re-apply them. On failure (existing blueprint
        # preserved) we deliberately keep the pending deltas so the user can
        # retry from the still-'pending' Regenerate button.
        archive_and_clear_refinement_feedback(cs)

    return {
        "draft_blueprint": draft_dict,
        "conversation_state": cs,
    }
