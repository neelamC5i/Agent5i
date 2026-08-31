"""
LangGraph StateGraph and state for the reimagination pipeline.

5-node topology with conditional routing after reimagination:
  catalog_node → reimagination_node → [has nodes?]
    yes → auto_repair_node → prompt_rule_validator_node → layout_node → END
    no → END
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


class ReimaginationState(BaseModel):
    """Shared state for the reimagination LangGraph pipeline."""

    # --- input ---
    asis_process: Dict[str, Any] = Field(default_factory=dict)
    domain: str = ""
    user_id: str = ""

    # --- catalog_node output ---
    examples: List[Dict[str, Any]] = Field(default_factory=list)
    available_agents: List[Dict[str, Any]] = Field(default_factory=list)
    available_tools: List[Dict[str, Any]] = Field(default_factory=list)
    domain_summary: str = ""
    catalog_failed: bool = False

    # --- reimagination_node output ---
    draft: Optional[Dict[str, Any]] = None

    # --- auto_repair_node output ---
    repair_log: List[str] = Field(default_factory=list)

    # --- layout_node output ---
    final_output: Optional[Dict[str, Any]] = None

    # --- error tracking ---
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------


def _after_reimagination(state: Any) -> str:
    draft = state.draft if hasattr(state, "draft") else state.get("draft")
    draft = draft or {}
    if draft.get("nodes"):
        return "auto_repair_node"
    logger.warning("Reimagination produced empty draft — skipping to END")
    return END


def build_reimagination_graph():
    """Construct and compile the reimagination StateGraph."""
    from planner.services.reimagination.nodes import (
        auto_repair_node,
        example_node,
        layout_node,
        prompt_rule_validator_node,
        reimagination_node,
    )

    graph = StateGraph(ReimaginationState)

    graph.add_node("catalog_node", example_node)
    graph.add_node("reimagination_node", reimagination_node)
    graph.add_node("auto_repair_node", auto_repair_node)
    graph.add_node("prompt_rule_validator_node", prompt_rule_validator_node)
    graph.add_node("layout_node", layout_node)

    graph.set_entry_point("catalog_node")

    graph.add_edge("catalog_node", "reimagination_node")
    graph.add_conditional_edges(
        "reimagination_node",
        _after_reimagination,
        {"auto_repair_node": "auto_repair_node", END: END},
    )
    graph.add_edge("auto_repair_node", "prompt_rule_validator_node")
    graph.add_edge("prompt_rule_validator_node", "layout_node")
    graph.add_edge("layout_node", END)

    compiled = graph.compile()
    logger.info("Planner reimagination LangGraph compiled (5-node)")
    return compiled


# Lazy singleton
_reimagination_graph = None


def get_reimagination_graph():
    global _reimagination_graph
    if _reimagination_graph is None:
        _reimagination_graph = build_reimagination_graph()
    return _reimagination_graph
