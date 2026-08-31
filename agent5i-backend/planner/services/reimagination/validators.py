"""
Post-validation scrubbing for the reimagined draft.

Strips fabricated metrics from node/edge descriptions — concrete percentages,
dollar amounts, and time-saving claims that the LLM occasionally hallucinates
despite system-prompt rules. We strip rather than reject so that one bad
phrase doesn't sink an otherwise-good draft. Every drop is reported as a
human-readable note so the caller can append them to ``repair_log``.

Ported from the OLD FastAPI backend
``backend/services/reimagination/validators.py``. The ``prompt_rule_validator_node``
itself lives in ``nodes.py``; this module exposes only the pure scrub helpers
(``scrub_text`` / ``scrub_draft``) so they can be reused by ``layout_node`` too.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List


# Patterns derived from the system-prompt forbidden-phrases list. Tuned for
# precision over recall — we want to catch "saves 20 hours" but not strip
# legitimate numeric content like "Step 1" or "Phase 2".
_FORBIDDEN_PATTERNS: List[re.Pattern[str]] = [
    re.compile(r"\b\d+(?:\.\d+)?\s*%", re.IGNORECASE),                          # 20%, 17.5 %
    re.compile(r"\$\s?\d+(?:,\d{3})*(?:\.\d+)?(?:\s?[kKmMbB])?"),                # $5,000, $1.2M
    re.compile(r"\b\d+(?:\.\d+)?\s*x\s+(?:faster|quicker|reduction|speedup|improvement)", re.IGNORECASE),
    re.compile(r"\bsav(?:e|es|ed|ing)\s+(?:up\s+to\s+)?\d+(?:\.\d+)?\s*(?:hours?|hrs?|minutes?|mins?|days?|weeks?)\b", re.IGNORECASE),
    re.compile(r"\breduc(?:e|es|ed|ing)\s+(?:by\s+)?\d+(?:\.\d+)?\s*%", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?\s*(?:hours?|hrs?|minutes?|mins?|days?|weeks?)\s+(?:saved|reduction|faster)", re.IGNORECASE),
    re.compile(r"\bROI\s+of\s+\d", re.IGNORECASE),
]

# Fields scrubbed on each node/edge.
_NODE_TEXT_FIELDS = ("description", "label", "name")
_EDGE_TEXT_FIELDS = ("label", "condition")
_SAFE_TEXT_FALLBACK = "Metric claim removed; describe impact qualitatively."


def _scrub(value: Any, drops: List[str], context: str) -> Any:
    if not isinstance(value, str) or not value:
        return value
    cleaned = value
    for pat in _FORBIDDEN_PATTERNS:
        for match in pat.findall(cleaned):
            drops.append(f"{context}: removed '{match}'")
        cleaned = pat.sub("", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.;:-")
    return cleaned if cleaned else _SAFE_TEXT_FALLBACK


def scrub_text(value: str, context: str = "text") -> tuple[str, List[str]]:
    drops: List[str] = []
    cleaned = _scrub(value, drops, context)
    return str(cleaned), drops


def scrub_draft(draft: Dict[str, Any]) -> List[str]:
    """Mutate ``draft`` in place; return list of human-readable drop notes."""
    drops: List[str] = []
    for node in draft.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        nid = node.get("id") or "<no-id>"
        for field in _NODE_TEXT_FIELDS:
            if field in node:
                node[field] = _scrub(node[field], drops, f"node[{nid}].{field}")
    for edge in draft.get("edges") or []:
        if not isinstance(edge, dict):
            continue
        eid = edge.get("id") or f"{edge.get('source')}->{edge.get('target')}"
        for field in _EDGE_TEXT_FIELDS:
            if field in edge:
                edge[field] = _scrub(edge[field], drops, f"edge[{eid}].{field}")
    if isinstance(draft.get("rationale"), str):
        draft["rationale"] = _scrub(
            draft["rationale"], drops, "draft.rationale"
        )
    return drops
