"""
Gap detector — given the synthesized blueprint and the parser-flagged
"unclear" notes, produce a short list of clarifying questions to ask the
user in chat. The questions seed Conversation.conversation_state so the
existing chat refinement loop walks the user through them.

Falls back to deterministic structural checks when the LLM is unavailable.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Tuple

from planner.services.llm import get_llm_client

logger = logging.getLogger(__name__)


MAX_QUESTIONS = 6


_GAP_SYSTEM = (
    "You are reviewing an AS-IS process blueprint extracted from uploaded "
    "documents. Identify ambiguous, missing, or contradictory elements that a "
    "human reviewer should confirm before the blueprint is used downstream. "
    "Be specific — reference node names, not generic categories."
)


_GAP_USER_TEMPLATE = """Blueprint:
{blueprint_json}

Unclear notes from parsers:
{unclear_notes}

Return JSON ONLY:
{{
  "questions": [
    "<one question, ~one sentence each>",
    ...
  ]
}}

Rules:
- Maximum {max_q} questions.
- Each question must reference a specific node, edge, or actor.
- Skip generic questions ("is this correct?"). Ask only what's actually unclear.
- If the blueprint looks complete and unambiguous, return an empty list.
"""


def detect_gaps(blueprint: Dict[str, Any], unclear_notes: List[Tuple[str, str]]) -> List[str]:
    structural = _structural_questions(blueprint)
    llm_questions = _llm_questions(blueprint, unclear_notes)

    # Combine deterministic + LLM questions, dedup, cap.
    seen: set[str] = set()
    out: List[str] = []
    for q in structural + llm_questions:
        norm = q.strip()
        key = norm.lower()
        if not norm or key in seen:
            continue
        out.append(norm)
        seen.add(key)
        if len(out) >= MAX_QUESTIONS:
            break
    logger.info(
        "upload_gap_detection_completed node_count=%d edge_count=%d unclear_note_count=%d structural_question_count=%d llm_question_count=%d returned_question_count=%d",
        len(blueprint.get("nodes") or []), len(blueprint.get("edges") or []),
        len(unclear_notes), len(structural), len(llm_questions), len(out),
    )
    return out


def _structural_questions(bp: Dict[str, Any]) -> List[str]:
    """Cheap deterministic checks that don't need an LLM."""
    questions: List[str] = []
    nodes = bp.get("nodes") or []
    edges = bp.get("edges") or []

    if not nodes:
        return ["No process steps were extracted — could you describe the first step in this process?"]

    starts = [n for n in nodes if n.get("type") == "start"]
    ends = [n for n in nodes if n.get("type") == "end"]
    if not starts:
        questions.append("I couldn't identify the trigger / starting event — what kicks this process off?")
    if not ends:
        questions.append("I couldn't identify a clear end state — when is this process considered complete?")

    # Orphan nodes (no incoming or outgoing edges, ignoring start/end roles).
    incoming: Dict[str, int] = {}
    outgoing: Dict[str, int] = {}
    for e in edges:
        outgoing[e.get("source")] = outgoing.get(e.get("source"), 0) + 1
        incoming[e.get("target")] = incoming.get(e.get("target"), 0) + 1

    for n in nodes:
        nid = n.get("id")
        ntype = n.get("type") or "task"
        if ntype not in ("start", "end") and incoming.get(nid, 0) == 0 and outgoing.get(nid, 0) == 0:
            label = n.get("name") or nid
            questions.append(f'"{label}" appears in the diagram but isn\'t connected — is this step part of the flow?')

    # Decisions without branch labels.
    for n in nodes:
        if n.get("decision_point"):
            nid = n.get("id")
            outs = [e for e in edges if e.get("source") == nid]
            unlabeled = [e for e in outs if not (e.get("label") or "").strip()]
            if len(outs) >= 2 and unlabeled:
                label = n.get("name") or nid
                questions.append(f'The decision "{label}" has unlabeled branches — what conditions route to each path?')

    return questions


def _llm_questions(bp: Dict[str, Any], unclear_notes: List[Tuple[str, str]]) -> List[str]:
    if not bp.get("nodes"):
        return []

    compact_bp = {
        "name": bp.get("name"),
        "nodes": [
            {
                "id": n.get("id"),
                "name": n.get("name"),
                "type": n.get("type"),
                "swimlane": n.get("swimlane"),
            }
            for n in bp.get("nodes", [])
        ],
        "edges": [
            {"source": e.get("source"), "target": e.get("target"), "label": e.get("label")}
            for e in bp.get("edges", [])
        ],
    }

    notes_text = "\n".join(f"- [{src}] {note}" for src, note in unclear_notes) or "(none)"

    prompt = _GAP_USER_TEMPLATE.format(
        blueprint_json=json.dumps(compact_bp, indent=2)[:30_000],
        unclear_notes=notes_text,
        max_q=MAX_QUESTIONS,
    )

    client = get_llm_client()
    try:
        response = client.chat_completion(
            messages=[
                {"role": "system", "content": _GAP_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=800,
            response_format={"type": "json_object"},
        )
    except Exception:
        logger.exception("[upload_pipeline] gap detector LLM call failed")
        return []

    raw = (response.get("content") or "").strip()
    parsed = client.extract_json_from_response(raw) or {}
    questions = parsed.get("questions") or []
    return [str(q) for q in questions if q]
