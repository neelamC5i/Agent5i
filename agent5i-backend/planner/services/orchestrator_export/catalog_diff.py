"""Diff a Reimagined blueprint's nodes against the platform's SDK catalog
(agents/tools actually available to the exporting user), so gaps can be
surfaced before export.

Reuses workflow_chat.services.catalog_service.get_workflow_catalog verbatim
- it already applies the correct visibility/approval rules per source type
(built-in tools always visible, custom tools/agents once approved or owned
by the requesting user, etc).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from workflow_chat.services.catalog_service import get_workflow_catalog

logger = logging.getLogger(__name__)

# Keyword heuristic mirrored from
# planner.services.reimagination.repair_helpers.ensure_agent_tool_swimlanes,
# adapted to a single node's own text (the original operates over the whole
# draft) so "is this node meant to be automated" classification stays
# consistent with how the reimagination pipeline itself reasons about intent.
_AGENT_INTENT_TERMS = ("agent", "ai ", "llm", "reasoning")
_TOOL_INTENT_TERMS = ("tool", "automation", "automated", "integration")
_AUTOMATION_SWIMLANES = {"ai agents", "tools"}


@dataclass
class CatalogEntry:
    name: str
    kind: str  # "agent" | "custom-agent" | "custom-supervisor" | "custom-sequential" | "agent_tool" | "mcp_tool" | "toolkit_tool"
    raw: Dict[str, Any]


@dataclass
class MatchedNode:
    node_id: str
    matched_name: str
    matched_kind: str
    catalog_entry: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {"node_id": self.node_id, "matched_name": self.matched_name, "matched_kind": self.matched_kind}


@dataclass
class UnmatchedNode:
    node_id: str
    node_name: str
    reason: str  # "no_catalog_match" | "not_agent_or_tool_intent"
    blocking: bool
    intent: str = "manual"  # "agent" | "tool" | "manual"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_name": self.node_name,
            "reason": self.reason,
            "blocking": self.blocking,
            "intent": self.intent,
        }


@dataclass
class CatalogDiffReport:
    matched: List[MatchedNode] = field(default_factory=list)
    unmatched: List[UnmatchedNode] = field(default_factory=list)

    def matched_entry_for(self, node_id: str) -> Optional[MatchedNode]:
        return next((m for m in self.matched if m.node_id == node_id), None)

    def intent_for(self, node_id: str) -> str:
        entry = next((u for u in self.unmatched if u.node_id == node_id), None)
        return entry.intent if entry else "manual"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "matched": [m.to_dict() for m in self.matched],
            "unmatched": [u.to_dict() for u in self.unmatched],
        }


def _flatten_catalog(catalog: Dict[str, Any]) -> List[CatalogEntry]:
    entries: List[CatalogEntry] = []
    for item in catalog.get("agent_tools") or []:
        if item.get("name"):
            entries.append(CatalogEntry(item["name"], "agent_tool", item))
    for item in catalog.get("mcp_tools") or []:
        if item.get("name"):
            entries.append(CatalogEntry(item["name"], "mcp_tool", item))
    for item in catalog.get("toolkit_tools") or []:
        if item.get("name"):
            entries.append(CatalogEntry(item["name"], "toolkit_tool", item))
    for category in catalog.get("agents") or []:
        for agent in category.get("agents") or []:
            if agent.get("name"):
                kind = agent.get("agent_type") or "agent"
                entries.append(CatalogEntry(agent["name"], kind, agent))
    return entries


def _classify_intent(node: Dict[str, Any]) -> str:
    """Classify an unmatched blueprint node as agent / tool / manual so the
    mapper can emit the correct placeholder kind. Swimlane wins when set to
    the Planner's canonical automation lanes; otherwise fall back to keyword
    heuristics against the node's own text (mirrors the reasoning in
    reimagination.repair_helpers.ensure_agent_tool_swimlanes)."""
    swimlane = str(node.get("swimlane") or "").strip().lower()
    if swimlane == "ai agents":
        return "agent"
    if swimlane == "tools":
        return "tool"

    text = " ".join(
        str(node.get(field) or "") for field in ("name", "label", "description")
    ).lower()
    is_activity = node.get("type") == "activity"
    if is_activity and any(term in text for term in _AGENT_INTENT_TERMS):
        return "agent"
    if is_activity and any(term in text for term in _TOOL_INTENT_TERMS):
        return "tool"
    return "manual"


def resolve_override(user, kind: str, name: str) -> Optional[Dict[str, Any]]:
    """Look up a user-chosen replacement against the live catalog.

    Returns {"kind": <catalog_kind>, "raw": <catalog_entry>} so callers
    always get the authoritative kind, not the user-supplied one (users often
    pick the wrong kind from the dropdown).

    Lookup order:
      1. Exact kind + exact name match
      2. Case-insensitive name match (any kind) — handles capitalisation
         differences and kind mismatches from the UI dropdown
    """
    catalog = get_workflow_catalog(user)
    entries = _flatten_catalog(catalog)
    name_lower = name.lower()

    for entry in entries:
        if entry.kind == kind and entry.name == name:
            logger.debug(
                "orchestrator_catalog_override_resolved user_id=%s requested_kind=%s resolved_kind=%s match=exact",
                user.id, kind, entry.kind,
            )
            return {"kind": entry.kind, "raw": entry.raw}

    for entry in entries:
        if entry.name.lower() == name_lower:
            logger.info(
                "orchestrator_catalog_override_resolved user_id=%s requested_kind=%s resolved_kind=%s match=name_fallback",
                user.id, kind, entry.kind,
            )
            return {"kind": entry.kind, "raw": entry.raw}

    logger.warning(
        "orchestrator_catalog_override_unresolved user_id=%s requested_kind=%s catalog_entry_count=%d",
        user.id, kind, len(entries),
    )
    return None


def diff_against_catalog(blueprint: Dict[str, Any], user) -> CatalogDiffReport:
    logger.info(
        "orchestrator_catalog_diff_started user_id=%s blueprint_node_count=%d",
        user.id, len(blueprint.get("nodes") or []),
    )
    catalog = get_workflow_catalog(user)
    entries = _flatten_catalog(catalog)

    by_exact_name: Dict[str, CatalogEntry] = {}
    by_lower_name: Dict[str, CatalogEntry] = {}
    for e in entries:
        if e.name in by_exact_name:
            logger.warning(
                "Catalog name collision: '%s' appears as both %s and %s; last wins.",
                e.name, by_exact_name[e.name].kind, e.kind,
            )
        by_exact_name[e.name] = e
        by_lower_name[e.name.lower()] = e

    report = CatalogDiffReport()
    for node in blueprint.get("nodes") or []:
        node_id = node.get("id")
        if not node_id or node.get("type") in {"input", "output"}:
            continue  # lifecycle bookends never become executable steps

        candidate_names = [
            node.get("name"), node.get("label"), node.get("performed_task_from_asis"),
        ]
        matched_entry: Optional[CatalogEntry] = None
        matched_on: Optional[str] = None
        for candidate in candidate_names:
            if not candidate:
                continue
            if candidate in by_exact_name:
                matched_entry = by_exact_name[candidate]
                matched_on = candidate
                break
            if candidate.lower() in by_lower_name:
                matched_entry = by_lower_name[candidate.lower()]
                matched_on = candidate
                break

        if matched_entry is not None:
            report.matched.append(MatchedNode(
                node_id=node_id,
                matched_name=matched_entry.name,
                matched_kind=matched_entry.kind,
                catalog_entry=matched_entry.raw,
            ))
        else:
            intent = _classify_intent(node)
            blocking = intent != "manual"
            report.unmatched.append(UnmatchedNode(
                node_id=node_id,
                node_name=node.get("name") or node.get("label") or node_id,
                reason="no_catalog_match" if blocking else "not_agent_or_tool_intent",
                blocking=blocking,
                intent=intent,
            ))

    logger.info(
        "orchestrator_catalog_diff_completed user_id=%s catalog_entry_count=%d matched_count=%d unmatched_count=%d blocking_unmatched_count=%d",
        user.id, len(entries), len(report.matched), len(report.unmatched),
        sum(1 for item in report.unmatched if item.blocking),
    )
    return report
