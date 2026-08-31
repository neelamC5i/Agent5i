"""Shared graph algorithms used by the reimagination pipeline and by
planner.services.orchestrator_export.

Kept dependency-free (stdlib only) so it can be imported from either package
without pulling in the reimagination pipeline's LLM/vector-store dependencies.
"""

from __future__ import annotations

import logging
from collections import deque
from typing import Any, Dict, List, Set

logger = logging.getLogger(__name__)


def topological_levels(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Dict[str, int]:
    """Assign topological levels via Kahn's algorithm (cycle-safe)."""
    node_ids: Set[str] = {n["id"] for n in nodes if n.get("id")}
    in_degree: Dict[str, int] = {nid: 0 for nid in node_ids}
    adj: Dict[str, List[str]] = {nid: [] for nid in node_ids}

    for edge in edges:
        src = edge.get("source", "")
        tgt = edge.get("target", "")
        if src in node_ids and tgt in node_ids:
            adj[src].append(tgt)
            in_degree[tgt] = in_degree.get(tgt, 0) + 1

    level: Dict[str, int] = {}
    queue: deque = deque()

    for nid in node_ids:
        if in_degree[nid] == 0:
            queue.append(nid)
            level[nid] = 0

    while queue:
        current = queue.popleft()
        current_level = level[current]
        for neighbor in adj[current]:
            in_degree[neighbor] -= 1
            level[neighbor] = max(level.get(neighbor, 0), current_level + 1)
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    # Nodes still missing are part of a cycle — space them after the last column
    fallback_level = max(level.values()) + 1 if level else 0
    cycle_members: List[str] = []
    for nid in node_ids:
        if nid not in level:
            level[nid] = fallback_level
            cycle_members.append(nid)

    if cycle_members:
        logger.warning(
            "Cycle detected: %d nodes assigned to fallback level %d: %s",
            len(cycle_members), fallback_level, cycle_members[:5],
        )

    return level
