"""
Tracker seeder — initial tracker scores from upload-pipeline artifacts.

Reuses the chat-turn scoring rubric in ``tracker_node.score_tracker`` so the
tracker buckets show a meaningful baseline the moment a user lands on /chat
after finishing an upload session, instead of starting at 0% / 0% / 0%.

The seeder packages the synthesized blueprint plus any salient text from
extracted document payloads into a synthetic "transcript" that the existing
LLM rubric can score, then returns the resulting tracker and overall
completion percentage. On LLM failure the caller receives an empty tracker
and 0.0 — synthesis must not fail because seeding failed.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from planner.services.chat_graph.tracker_node import score_tracker
from planner.services.chat_graph.state import new_empty_tracker

logger = logging.getLogger(__name__)


_MAX_EXTRACTED_TEXT_CHARS = 6000
_PER_DOC_TEXT_CHARS = 1500


def _coerce_text(value: Any) -> str:
    """Best-effort flatten of an extracted-field value into a short string."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float, bool)):
        return str(value)
    if isinstance(value, list):
        return "; ".join(_coerce_text(v) for v in value if v)
    if isinstance(value, dict):
        # Pick a few likely-textual fields to keep token budget under control.
        for key in ("text", "summary", "description", "content", "value", "name"):
            if key in value and value[key]:
                return _coerce_text(value[key])
        return ""
    return str(value)


def _summarize_extracted(extracted_payloads: List[Dict[str, Any]]) -> str:
    """Compact textual summary of parser outputs.

    Parsers emit varied shapes (PDF text, image VLM JSON, Celonis tables,
    BPMN XML-derived JSON), so we collect a small bounded sample of any
    free-text fields rather than enforcing one schema.
    """
    if not extracted_payloads:
        return ""

    parts: List[str] = []
    remaining = _MAX_EXTRACTED_TEXT_CHARS
    for idx, payload in enumerate(extracted_payloads, start=1):
        if remaining <= 0:
            break
        if not isinstance(payload, dict):
            continue

        # Prioritise high-signal text fields when present.
        snippets: List[str] = []
        for key in (
            "summary",
            "description",
            "process_description",
            "narrative",
            "raw_text",
            "text",
        ):
            text = _coerce_text(payload.get(key))
            if text:
                snippets.append(text)

        # Surface notes the parser flagged as unclear — useful evidence for
        # the scorer because they typically describe what the doc *did*
        # contain, just not unambiguously.
        unclear = payload.get("unclear")
        if isinstance(unclear, list) and unclear:
            unclear_text = "; ".join(_coerce_text(u) for u in unclear if u)
            if unclear_text:
                snippets.append(f"Unclear notes: {unclear_text}")

        if not snippets:
            continue

        block = " | ".join(snippets)[:_PER_DOC_TEXT_CHARS]
        parts.append(f"Document {idx}: {block}")
        remaining -= len(block)

    if not parts:
        return ""
    return "Extracted document content:\n" + "\n".join(parts)


def _seed_message(blueprint: Dict[str, Any], doc_count: int) -> str:
    """The synthetic user message that frames the scoring call."""
    name = blueprint.get("name") if isinstance(blueprint, dict) else None
    name = name or "the imported process"
    return (
        f"I have uploaded {doc_count} document(s) describing {name}. "
        "Use the parsed blueprint and extracted content shown in the "
        "transcript as the AS-IS process capture and score the tracker."
    )


async def seed_tracker_from_synthesis(
    *,
    blueprint: Dict[str, Any],
    extracted_payloads: List[Dict[str, Any]],
    domain: Optional[str],
) -> Tuple[Dict[str, Any], float]:
    """Score an initial tracker from a synthesized blueprint + parsed docs.

    Returns ``(tracker, completion_percentage)``. On any failure returns
    ``(new_empty_tracker(), 0.0)`` so synthesis can proceed unaffected.
    """

    if not isinstance(blueprint, dict):
        return new_empty_tracker(), 0.0

    extracted_summary = _summarize_extracted(extracted_payloads or [])

    # Build a one-turn synthetic transcript. The assistant message carries
    # the extracted document content (so it appears in the scorer's
    # transcript section); the blueprint itself is passed through
    # ``current_blueprint`` so ``score_tracker`` formats it consistently
    # with how subsequent chat turns will see it.
    synthetic_history: List[Dict[str, str]] = []
    if extracted_summary:
        synthetic_history.append({"role": "assistant", "content": extracted_summary})

    message = _seed_message(blueprint, len(extracted_payloads or []))

    guarded, completion_pct = await score_tracker(
        conversation_history=synthetic_history,
        message=message,
        domain=domain or "",
        current_tracker=new_empty_tracker(),
        process_description=str(blueprint.get("name") or "")[:500],
        current_blueprint=blueprint,
    )

    if guarded is None or completion_pct is None:
        logger.warning(
            "[tracker_seeder] LLM scoring failed; returning empty tracker"
        )
        return new_empty_tracker(), 0.0

    logger.info(
        "[tracker_seeder] seeded tracker: intent=%.1f process=%.1f deps=%.1f overall=%.1f",
        guarded.get("intent_pct", 0.0),
        guarded.get("process_pct", 0.0),
        guarded.get("dependencies_pct", 0.0),
        completion_pct,
    )
    return guarded, completion_pct
