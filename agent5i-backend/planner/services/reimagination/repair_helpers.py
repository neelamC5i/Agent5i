"""
Deterministic repair primitives for the reimagination pipeline.

Extracted from ``auto_repair_node`` so that the orchestrating LangGraph node
stays small and readable. Each helper mutates the passed-in nodes/edges
lists in place (or returns the rebuilt list when filtering) and appends
human-readable warnings to the returned list.

Tests target the public functions in this module directly.
"""

from __future__ import annotations

import uuid
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Set, Tuple


# Tuned by hand against representative AS-IS / TO-BE corpora. See PRODUCTION
# AUDIT §4.2 for the historical reasoning. Lower values link more orphans
# but risk wiring conceptually unrelated steps; higher values leave more
# orphans for manual cleanup.
_MIN_ORPHAN_SIMILARITY = 0.25
_MIN_PERFORMED_TASK_SIMILARITY = 0.4

SYNTHETIC_START_ID = "__synthetic_start__"
SYNTHETIC_END_ID = "__synthetic_end__"


def safe_name(value: Any) -> str:
    """Coerce a node name to str so ``.lower()`` never raises."""
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    return str(value)


def _normalise_edge_text(value: Any) -> str:
    return str(value or "").strip().lower()


def _edge_dedupe_key(edge: Dict[str, Any]) -> Tuple[str, str, str, str]:
    return (
        str(edge.get("source") or "").strip(),
        str(edge.get("target") or "").strip(),
        _normalise_edge_text(edge.get("label")),
        _normalise_edge_text(edge.get("condition")),
    )


def _normalised_name(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def _default_kind(node: Dict[str, Any]) -> str:
    ntype = str(node.get("type") or "default").strip().lower()
    if ntype in {"input", "output"}:
        return "event"
    if ntype in {"decision", "parallel_gateway"} or node.get("decision_point"):
        return "decision"
    return "activity"


def _is_synthetic_event_id(node_id: str) -> bool:
    return node_id in {SYNTHETIC_START_ID, SYNTHETIC_END_ID}


def _is_event_node(node: Dict[str, Any], expected_type: str | None = None) -> bool:
    node_id = str(node.get("id") or "")
    ntype = str(node.get("type") or "").strip().lower()
    if expected_type and ntype != expected_type:
        return False
    return node.get("kind") == "event" or _is_synthetic_event_id(node_id)


def _asis_business_names(asis_nodes: List[Dict[str, Any]]) -> Set[str]:
    """Names that identify real AS-IS work, excluding lifecycle bookends."""
    names: Set[str] = set()
    lifecycle_names = {
        "start",
        "end",
        "process start",
        "process end",
        "process complete",
        "complete",
    }
    for node in asis_nodes:
        if not isinstance(node, dict):
            continue
        node_id = str(node.get("id") or "")
        ntype = str(node.get("type") or "").strip().lower()
        kind = node.get("kind")
        label = _normalised_name(node.get("name") or node.get("label") or node_id)
        if _is_synthetic_event_id(node_id) or kind == "event":
            continue
        if ntype in {"input", "output", "start", "end"} and label in lifecycle_names:
            continue
        for value in (node.get("name"), node.get("label"), node_id):
            normalised = _normalised_name(value)
            if normalised:
                names.add(normalised)
    return names


def _matches_asis_business_name(node: Dict[str, Any], asis_names: Set[str]) -> bool:
    if not asis_names:
        return False
    for value in (
        node.get("performed_task_from_asis"),
        node.get("name"),
        node.get("label"),
    ):
        normalised = _normalised_name(value)
        if normalised and normalised in asis_names:
            return True
    return False


def _looks_like_activity(node: Dict[str, Any], asis_names: Set[str]) -> bool:
    ntype = str(node.get("type") or "").strip().lower()
    if ntype not in {"input", "output"}:
        return False
    if _is_synthetic_event_id(str(node.get("id") or "")):
        return False
    if node.get("kind") in {"activity", "decision", "subprocess"}:
        return True
    if node.get("performed_task_from_asis"):
        return True
    if _matches_asis_business_name(node, asis_names):
        return True
    swimlane = _normalised_name(node.get("swimlane"))
    if swimlane in {"ai agents", "tools"}:
        return True
    return False


def _unique_id(base_id: str, existing_ids: Set[str]) -> str:
    if base_id not in existing_ids:
        return base_id
    suffix = 2
    while f"{base_id}_{suffix}" in existing_ids:
        suffix += 1
    return f"{base_id}_{suffix}"


def _degree_maps(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Tuple[Dict[str, int], Dict[str, int]]:
    incoming: Dict[str, int] = {n["id"]: 0 for n in nodes if n.get("id")}
    outgoing: Dict[str, int] = {n["id"]: 0 for n in nodes if n.get("id")}
    for edge in edges:
        src = edge.get("source")
        tgt = edge.get("target")
        if src in outgoing:
            outgoing[src] += 1
        if tgt in incoming:
            incoming[tgt] += 1
    return incoming, outgoing


def _add_edge_if_missing(
    edges: List[Dict[str, Any]],
    source: str,
    target: str,
) -> bool:
    if any(e.get("source") == source and e.get("target") == target for e in edges):
        return False
    edges.append({
        "id": f"e_{source}_{target}",
        "source": source,
        "target": target,
        "label": "next",
        "condition": None,
    })
    return True


def remove_dangling_edges(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[str]]:
    node_ids: Set[str] = {n["id"] for n in nodes if n.get("id")}
    warnings: List[str] = []
    valid: List[Dict[str, Any]] = []
    for e in edges:
        src = e.get("source", "")
        tgt = e.get("target", "")
        if src in node_ids and tgt in node_ids:
            valid.append(e)
        else:
            warnings.append(f"Removed dangling edge {src} -> {tgt}")
    return valid, warnings


def deduplicate_edges(edges: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    seen: Set[Tuple[str, str, str, str]] = set()
    deduped: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for e in edges:
        key = _edge_dedupe_key(e)
        if key in seen:
            warnings.append(f"Removed duplicate edge {key[0]} -> {key[1]}")
        else:
            seen.add(key)
            deduped.append(e)
    return deduped, warnings


def ensure_lifecycle_bookends(
    asis_nodes: List[Dict[str, Any]],
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> List[str]:
    """Ensure lifecycle events exist without retyping business activities."""
    if not nodes:
        return []

    warnings: List[str] = []

    asis_names = _asis_business_names(asis_nodes)
    existing_ids: Set[str] = {n["id"] for n in nodes if n.get("id")}

    for node in nodes:
        ntype = str(node.get("type") or "default").strip().lower()
        node["type"] = ntype
        node["kind"] = node.get("kind") or _default_kind(node)
        if _is_synthetic_event_id(str(node.get("id") or "")):
            node["kind"] = "event"
            if node.get("id") == SYNTHETIC_START_ID:
                node["type"] = "input"
            elif node.get("id") == SYNTHETIC_END_ID:
                node["type"] = "output"

        if _looks_like_activity(node, asis_names):
            old_type = node.get("type")
            node["type"] = "default"
            node["kind"] = "activity"
            node["decision_point"] = bool(node.get("decision_point") and old_type == "decision")
            warnings.append(
                f"Demoted lifecycle-looking business node '{node.get('id')}' "
                f"from {old_type} to default/activity"
            )

    has_start = any(_is_event_node(node, "input") for node in nodes)
    has_end = any(_is_event_node(node, "output") for node in nodes)

    if not has_start:
        incoming, _ = _degree_maps(nodes, edges)
        roots = [
            n["id"] for n in nodes
            if n.get("id")
            and not _is_event_node(n)
            and incoming.get(n["id"], 0) == 0
        ]
        if not roots:
            first_business = next((n["id"] for n in nodes if n.get("id") and not _is_event_node(n)), None)
            roots = [first_business] if first_business else []

        start_id = _unique_id(SYNTHETIC_START_ID, existing_ids)
        existing_ids.add(start_id)
        nodes.insert(0, {
            "id": start_id,
            "name": "Start",
            "label": "Start",
            "description": "Synthetic lifecycle start for the reimagined process.",
            "type": "input",
            "kind": "event",
            "swimlane": "System",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 0, "y": 0},
            "performed_task_from_asis": None,
        })
        for root in roots:
            _add_edge_if_missing(edges, start_id, root)
        warnings.append(f"Added synthetic input event '{start_id}'")

    if not has_end:
        _, outgoing = _degree_maps(nodes, edges)
        terminals = [
            n["id"] for n in nodes
            if n.get("id")
            and not _is_event_node(n)
            and outgoing.get(n["id"], 0) == 0
        ]
        if not terminals:
            last_business = next(
                (n["id"] for n in reversed(nodes) if n.get("id") and not _is_event_node(n)),
                None,
            )
            terminals = [last_business] if last_business else []

        end_id = _unique_id(SYNTHETIC_END_ID, existing_ids)
        existing_ids.add(end_id)
        nodes.append({
            "id": end_id,
            "name": "End",
            "label": "End",
            "description": "Synthetic lifecycle end for the reimagined process.",
            "type": "output",
            "kind": "event",
            "swimlane": "System",
            "decision_point": False,
            "conditions": None,
            "position": {"x": 0, "y": 0},
            "performed_task_from_asis": None,
        })
        for terminal in terminals:
            _add_edge_if_missing(edges, terminal, end_id)
        warnings.append(f"Added synthetic output event '{end_id}'")

    return warnings


def ensure_input_output_nodes(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> List[str]:
    """Backward-compatible wrapper; no longer mutates business nodes."""
    return ensure_lifecycle_bookends([], nodes, edges)


def merge_output_nodes(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Merge multiple output nodes into one.

    Re-targeting can create duplicates; the caller runs a final
    ``deduplicate_edges`` pass after this, so dedup is not done here.
    """
    output_nodes = [n for n in nodes if n.get("type") == "output"]
    if len(output_nodes) <= 1:
        return nodes, edges, []

    warnings: List[str] = []
    canonical = output_nodes[0]
    canonical_id = canonical["id"]
    extra_ids: Set[str] = {n["id"] for n in output_nodes[1:] if n.get("id")}

    warnings.append(
        f"Merged {len(extra_ids)} extra output nodes into '{canonical_id}'"
    )

    for edge in edges:
        if edge.get("target") in extra_ids:
            edge["target"] = canonical_id

    edges = [e for e in edges if e.get("source") not in extra_ids]
    nodes = [n for n in nodes if n["id"] not in extra_ids]
    return nodes, edges, warnings


def connect_dead_ends(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> List[str]:
    warnings: List[str] = []
    output_nodes = [n for n in nodes if n.get("type") == "output"]
    if not output_nodes:
        return warnings

    output_id = output_nodes[0]["id"]
    existing_pairs: Set[Tuple[str, str]] = {
        (e.get("source", ""), e.get("target", "")) for e in edges
    }

    for node in nodes:
        nid = node.get("id", "")
        ntype = node.get("type", "")
        if ntype == "output":
            continue
        sources: Set[str] = {e.get("source", "") for e in edges}
        if nid and nid not in sources:
            pair = (nid, output_id)
            if pair not in existing_pairs:
                edges.append({
                    "id": f"e_{nid}_{output_id}",
                    "source": nid,
                    "target": output_id,
                    "label": "next",
                })
                existing_pairs.add(pair)
                warnings.append(f"Connected dead-end '{nid}' to output")

    return warnings


def connect_orphans(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> List[str]:
    """Connect orphan nodes using name similarity above ``_MIN_ORPHAN_SIMILARITY``."""
    warnings: List[str] = []
    input_ids: Set[str] = {n["id"] for n in nodes if n.get("type") == "input" and n.get("id")}
    node_by_id = {n["id"]: n for n in nodes if n.get("id")}
    existing_pairs: Set[Tuple[str, str]] = {
        (e.get("source", ""), e.get("target", "")) for e in edges
    }

    for node in nodes:
        nid = node.get("id", "")
        if not nid or nid in input_ids:
            continue

        targets: Set[str] = {e.get("target", "") for e in edges}
        if nid in targets:
            continue

        connected_ids = [
            n["id"] for n in nodes
            if n["id"] in targets or n["id"] in input_ids
        ]
        if not connected_ids:
            continue

        best_match = None
        best_score = 0.0
        node_name = safe_name(node.get("name")).lower()
        for cid in connected_ids:
            cnode = node_by_id.get(cid, {})
            cname = safe_name(cnode.get("name")).lower()
            score = SequenceMatcher(None, node_name, cname).ratio()
            if score > best_score:
                best_score = score
                best_match = cid

        if best_match and best_score >= _MIN_ORPHAN_SIMILARITY:
            pair = (best_match, nid)
            if pair not in existing_pairs:
                edges.append({
                    "id": f"e_{best_match}_{nid}",
                    "source": best_match,
                    "target": nid,
                    "label": "next",
                })
                existing_pairs.add(pair)
                warnings.append(
                    f"Connected orphan '{nid}' from '{best_match}' "
                    f"(similarity={best_score:.2f})"
                )
        elif best_match:
            warnings.append(
                f"Orphan '{nid}' left unconnected — best match '{best_match}' "
                f"scored {best_score:.2f} (below threshold {_MIN_ORPHAN_SIMILARITY})"
            )

    return warnings


def fill_performed_task(
    asis_nodes: List[Dict[str, Any]],
    draft_nodes: List[Dict[str, Any]],
) -> List[str]:
    """Fuzzy-match draft nodes to AS-IS step names for performed_task_from_asis."""
    warnings: List[str] = []
    asis_names = [
        safe_name(n.get("name")).strip()
        for n in asis_nodes
        if n.get("type") not in ("input", "output") and n.get("name")
    ]

    if not asis_names:
        return warnings

    for node in draft_nodes:
        if node.get("performed_task_from_asis"):
            continue
        if node.get("type") in ("input", "output"):
            continue

        node_name = safe_name(node.get("name")).lower()
        best_name = None
        best_score = 0.0
        for aname in asis_names:
            score = SequenceMatcher(None, node_name, aname.lower()).ratio()
            if score > best_score:
                best_score = score
                best_name = aname

        if best_name and best_score >= _MIN_PERFORMED_TASK_SIMILARITY:
            node["performed_task_from_asis"] = best_name
        elif best_name:
            warnings.append(
                f"Node '{node.get('id')}' has no clear AS-IS match "
                f"(best: '{best_name}' at {best_score:.2f})"
            )

    return warnings


def ensure_agent_tool_swimlanes(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    available_agents: List[Dict[str, Any]] | None = None,
    available_tools: List[Dict[str, Any]] | None = None,
) -> List[str]:
    """Add automation swimlane nodes only when grounded by catalog or draft."""
    warnings: List[str] = []
    available_agents = available_agents or []
    available_tools = available_tools or []
    swimlanes = {(n.get("swimlane") or "").lower() for n in nodes}
    draft_text = " ".join(
        str(n.get(field) or "")
        for n in nodes
        for field in ("name", "label", "description", "swimlane")
    ).lower()
    has_agent_intent = any(
        term in draft_text for term in ("agent", "ai ", "llm", "reasoning")
    )
    has_tool_intent = any(
        term in draft_text for term in ("tool", "automation", "automated", "integration")
    )

    input_node_id = next(
        (n["id"] for n in nodes if n.get("type") == "input" and n.get("id")),
        None,
    )
    output_node_id = next(
        (n["id"] for n in nodes if n.get("type") == "output" and n.get("id")),
        None,
    )

    def _add_placeholder(new_id: str, name: str, swimlane: str, desc: str) -> None:
        nodes.append({
            "id": new_id,
            "name": name,
            "label": name,
            "description": desc,
            "type": "default",
            "swimlane": swimlane,
            "decision_point": False,
            "conditions": None,
            "position": {"x": 0, "y": 0},
            "performed_task_from_asis": None,
        })
        if input_node_id:
            edges.append({
                "id": f"e_{input_node_id}_{new_id}",
                "source": input_node_id,
                "target": new_id,
                "label": "next",
            })
        if output_node_id:
            edges.append({
                "id": f"e_{new_id}_{output_node_id}",
                "source": new_id,
                "target": output_node_id,
                "label": "next",
            })

    if "ai agents" not in swimlanes and (available_agents or has_agent_intent):
        aid = f"agent_{uuid.uuid4().hex[:6]}"
        agent = available_agents[0] if available_agents else {}
        name = agent.get("name") or "AI Agent Processing"
        desc = (
            agent.get("description")
            or "AI agent assists with intelligent decision-making and analysis."
        )
        _add_placeholder(
            aid, name, "AI Agents", desc,
        )
        warnings.append("Added placeholder AI Agents swimlane node")
    elif "ai agents" not in swimlanes:
        warnings.append("Skipped AI Agents placeholder: no catalog or draft signal")

    if "tools" not in swimlanes and (available_tools or has_tool_intent):
        tid = f"tool_{uuid.uuid4().hex[:6]}"
        tool = available_tools[0] if available_tools else {}
        name = tool.get("name") or "Automated Tool Execution"
        desc = (
            tool.get("description")
            or "Deterministic tool handles data processing and integration."
        )
        _add_placeholder(
            tid, name, "Tools", desc,
        )
        warnings.append("Added placeholder Tools swimlane node")
    elif "tools" not in swimlanes:
        warnings.append("Skipped Tools placeholder: no catalog or draft signal")

    return warnings


def sanitize_node_ids(nodes: List[Dict[str, Any]]) -> List[str]:
    warnings: List[str] = []
    for node in nodes:
        if not node.get("id"):
            new_id = f"node_{uuid.uuid4().hex[:8]}"
            node["id"] = new_id
            warnings.append(f"Assigned missing id: {new_id}")
    return warnings


def sanitize_edge_ids(edges: List[Dict[str, Any]]) -> List[str]:
    warnings: List[str] = []
    for edge in edges:
        if not edge.get("id"):
            src = edge.get("source", "x")
            tgt = edge.get("target", "y")
            new_id = f"e_{src}_{tgt}"
            edge["id"] = new_id
            warnings.append(f"Assigned missing edge id: {new_id}")
    return warnings
