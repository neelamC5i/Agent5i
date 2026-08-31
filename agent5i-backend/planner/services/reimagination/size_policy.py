"""Shared sizing policy for large AS-IS digest mode and validation."""

from __future__ import annotations


MAX_ASIS_NODES_FOR_PROMPT = 40
LARGE_PROCESS_MIN_ENHANCED_NODES = 30
LARGE_PROCESS_TARGET_NODE_RANGE = "30-60"


def get_effective_asis_node_count(asis_node_count: int) -> int:
    """Return the effective node count used for large-process validation."""
    return min(max(int(asis_node_count), 0), MAX_ASIS_NODES_FOR_PROMPT)


def get_min_expected_node_count(asis_node_count: int) -> int:
    """Minimum acceptable enhanced-node count for skeletal-output checks.

    Large AS-IS maps are intentionally condensed into a complete 30-60 node
    TO-BE graph, so they use an explicit compact-output threshold. Small and
    medium maps retain the stricter near-input-size expectation.
    """
    count = max(int(asis_node_count), 0)
    if count > MAX_ASIS_NODES_FOR_PROMPT:
        return LARGE_PROCESS_MIN_ENHANCED_NODES
    return max(3, count - 2)
