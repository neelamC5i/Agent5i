"""Structural validation of a Reimagined blueprint before it is exported to
the Orchestrator.

The reimagination pipeline (planner/services/reimagination/repair_helpers.py)
only ever treats these invariants as soft, best-effort warnings at
generation time (e.g. connect_orphans is similarity-threshold-gated and can
legitimately leave orphans; prompt_rule_validator_node only *logs* a warning
for an under-branched decision node). A persisted blueprint can also be
hand-edited afterward via Manual Edit, so export cannot trust the pipeline's
own guarantees — this module re-derives and enforces the same invariants as
hard, blocking rules.
"""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class Issue:
    code: str
    message: str
    node_id: Optional[str] = None
    edge_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "node_id": self.node_id,
            "edge_id": self.edge_id,
        }


@dataclass
class ValidationReport:
    errors: List[Issue] = field(default_factory=list)
    warnings: List[Issue] = field(default_factory=list)
    back_edges: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "errors": [i.to_dict() for i in self.errors],
            "warnings": [i.to_dict() for i in self.warnings],
        }


def _is_decision_node(node: Dict[str, Any]) -> bool:
    return bool(node.get("decision_point")) or node.get("type") == "decision"


def _degree_maps(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
):
    """Incoming/outgoing edge counts per node id.

    Small local duplicate of reimagination.repair_helpers._degree_maps
    (an internal, underscore-prefixed helper of another package) to avoid
    taking a dependency on it.
    """
    node_ids = [n["id"] for n in nodes if n.get("id")]
    incoming = {nid: 0 for nid in node_ids}
    outgoing = {nid: 0 for nid in node_ids}
    for edge in edges:
        src = edge.get("source")
        tgt = edge.get("target")
        if src in outgoing:
            outgoing[src] += 1
        if tgt in incoming:
            incoming[tgt] += 1
    return incoming, outgoing


def _topological_sort_ignoring_cycles(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, int]:
    """Topological sort treating cycles as ignorable; returns step number for each node.

    Nodes are assigned levels (step numbers) by their position in topological order.
    Back-edges (edges that point from a higher level to a lower level) are ignored.
    Returns {node_id: level}, where level is 0-indexed and dense.
    """
    node_ids = {n["id"] for n in nodes if n.get("id")}
    if not node_ids:
        return {}

    # Build adjacency ignoring cycles: only count in-degree once per unique (src, tgt) pair
    in_degree = {nid: 0 for nid in node_ids}
    adj: Dict[str, List[str]] = {nid: [] for nid in node_ids}
    for edge in edges:
        src, tgt = edge.get("source"), edge.get("target")
        if src in node_ids and tgt in node_ids and src != tgt:
            if tgt not in adj.get(src, []):  # avoid double-counting parallel edges
                adj.setdefault(src, []).append(tgt)
                in_degree[tgt] += 1

    # Kahn's algorithm
    queue = deque(nid for nid in node_ids if in_degree[nid] == 0)
    order = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for neighbor in adj.get(current, []):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    # Assign levels: any node not visited (part of a cycle) gets assigned after visited ones
    levels = {nid: idx for idx, nid in enumerate(order)}
    for nid in node_ids:
        if nid not in levels:
            levels[nid] = len(order)
    return levels


def _find_back_edges(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Identify back-edges (edges that create cycles).

    Returns a list of edge dicts that point from a node at a higher topological level
    to a node at a lower topological level (i.e., backward in the DAG).
    """
    node_ids = {n["id"] for n in nodes if n.get("id")}
    levels = _topological_sort_ignoring_cycles(nodes, edges)

    back_edges = []
    for edge in edges:
        src, tgt = edge.get("source"), edge.get("target")
        if src in node_ids and tgt in node_ids and src != tgt:
            src_level = levels.get(src, 0)
            tgt_level = levels.get(tgt, 0)
            if src_level > tgt_level:  # backward edge
                back_edges.append(edge)
    return back_edges


def validate_blueprint(blueprint: Dict[str, Any]) -> ValidationReport:
    """Validate a reimagined_blueprint dict for Orchestrator export.

    blueprint: dict with "nodes" (list) and "edges" (list) keys, matching the
    DraftWorkflow / WorkflowSchemaSerializer shape.
    """
    report = ValidationReport()
    nodes: List[Dict[str, Any]] = blueprint.get("nodes") or []
    edges: List[Dict[str, Any]] = blueprint.get("edges") or []

    if not nodes:
        report.errors.append(Issue("EMPTY_BLUEPRINT", "The blueprint has no nodes."))
        logger.warning("orchestrator_validation_completed valid=false node_count=0 edge_count=%d error_count=1 warning_count=0", len(edges))
        return report

    # --- node id integrity -------------------------------------------------
    seen_ids = set()
    node_ids = set()
    for node in nodes:
        nid = node.get("id")
        if not nid:
            report.errors.append(Issue("MISSING_NODE_ID", "A node is missing its id.", node_id=nid))
            continue
        if nid in seen_ids:
            report.errors.append(Issue("DUPLICATE_NODE_ID", f"Node id '{nid}' is used more than once.", node_id=nid))
            continue
        seen_ids.add(nid)
        node_ids.add(nid)

    # --- dangling edges ------------------------------------------------------
    valid_edges: List[Dict[str, Any]] = []
    for edge in edges:
        src, tgt = edge.get("source"), edge.get("target")
        if src not in node_ids or tgt not in node_ids:
            report.errors.append(Issue(
                "DANGLING_EDGE",
                f"Edge '{src}' -> '{tgt}' references a node that does not exist.",
                edge_id=edge.get("id"),
            ))
        else:
            valid_edges.append(edge)

    # --- self loops ------------------------------------------------------
    for edge in valid_edges:
        if edge.get("source") == edge.get("target"):
            report.errors.append(Issue(
                "SELF_LOOP",
                f"Node '{edge.get('source')}' has an edge to itself.",
                node_id=edge.get("source"),
                edge_id=edge.get("id"),
            ))

    # --- entry point ------------------------------------------------------
    incoming, outgoing = _degree_maps(nodes, valid_edges)
    entry_nodes = [n for n in nodes if n.get("id") in node_ids and n.get("type") == "input"]
    if not entry_nodes:
        zero_indegree = [nid for nid in node_ids if incoming.get(nid, 0) == 0]
        if len(zero_indegree) == 1:
            entry_ids = set(zero_indegree)
        elif not zero_indegree:
            report.errors.append(Issue("NO_ENTRY_POINT", "The process has no node to start from (every node has an incoming edge)."))
            entry_ids = set()
        else:
            report.errors.append(Issue(
                "MULTIPLE_ENTRY_POINTS",
                f"The process has {len(zero_indegree)} disconnected starting points: {', '.join(sorted(zero_indegree))}.",
            ))
            entry_ids = set(zero_indegree)
    elif len(entry_nodes) > 1:
        ids = [n["id"] for n in entry_nodes]
        report.errors.append(Issue(
            "MULTIPLE_ENTRY_POINTS",
            f"The process has {len(ids)} start nodes: {', '.join(ids)}.",
        ))
        entry_ids = set(ids)
    else:
        entry_ids = {entry_nodes[0]["id"]}

    # --- reachability (only meaningful once we have entry point(s)) -------
    if entry_ids:
        adj: Dict[str, List[str]] = {nid: [] for nid in node_ids}
        for edge in valid_edges:
            adj[edge["source"]].append(edge["target"])
        reachable = set()
        queue = deque(entry_ids)
        reachable.update(entry_ids)
        while queue:
            current = queue.popleft()
            for neighbor in adj.get(current, []):
                if neighbor not in reachable:
                    reachable.add(neighbor)
                    queue.append(neighbor)
        for nid in sorted(node_ids - reachable):
            report.errors.append(Issue("UNREACHABLE_NODE", f"Node '{nid}' is not reachable from the start of the process.", node_id=nid))

    # --- dead ends ------------------------------------------------------
    output_ids = {n["id"] for n in nodes if n.get("id") in node_ids and n.get("type") == "output"}
    for nid in sorted(node_ids):
        if nid in output_ids:
            continue
        if outgoing.get(nid, 0) == 0:
            report.errors.append(Issue("DEAD_END_NODE", f"Node '{nid}' has no outgoing edge and is not the process's end node.", node_id=nid))

    # --- back-edges / loops -------------------------------------------------
    back_edges = _find_back_edges(
        [n for n in nodes if n.get("id") in node_ids], valid_edges,
    )
    report.back_edges = back_edges
    if back_edges:
        back_edge_summary = "; ".join([f"'{e.get('source')}' → '{e.get('target')}'" for e in back_edges[:3]])
        if len(back_edges) > 3:
            back_edge_summary += f"; ... and {len(back_edges) - 3} more"
        report.warnings.append(Issue(
            "LOOP_MAPPED_TO_INTERRUPT",
            f"The process contains loops ({back_edge_summary}). Each loop will pause at the loop-back point for manual decision: resume to repeat, or proceed to skip.",
        ))

    # --- decision node branching ------------------------------------------
    for node in nodes:
        nid = node.get("id")
        if nid not in node_ids or not _is_decision_node(node):
            continue
        out_edges = [e for e in valid_edges if e.get("source") == nid]
        if len(out_edges) < 2:
            report.errors.append(Issue(
                "DECISION_INSUFFICIENT_BRANCHES",
                f"Decision node '{node.get('name', nid)}' has fewer than 2 outgoing branches.",
                node_id=nid,
            ))
        for edge in out_edges:
            if not (edge.get("condition") or edge.get("label")):
                report.errors.append(Issue(
                    "DECISION_UNLABELED_BRANCH",
                    f"An outgoing branch of decision node '{node.get('name', nid)}' has no condition or label.",
                    node_id=nid,
                    edge_id=edge.get("id"),
                ))

    # --- warnings (non-blocking) ------------------------------------------
    if len(output_ids) > 1:
        report.warnings.append(Issue(
            "MULTIPLE_OUTPUT_NODES",
            f"The process has {len(output_ids)} end nodes; they will be merged into one during export.",
        ))
    for node in nodes:
        if node.get("id") in node_ids and not node.get("swimlane"):
            report.warnings.append(Issue("SWIMLANE_MISSING", f"Node '{node.get('name', node.get('id'))}' has no swimlane.", node_id=node.get("id")))

    log = logger.warning if report.errors else logger.info
    log(
        "orchestrator_validation_completed valid=%s node_count=%d edge_count=%d error_count=%d warning_count=%d back_edge_count=%d error_codes=%s warning_codes=%s",
        report.is_valid, len(nodes), len(edges), len(report.errors),
        len(report.warnings), len(report.back_edges),
        sorted({issue.code for issue in report.errors}),
        sorted({issue.code for issue in report.warnings}),
    )
    return report
