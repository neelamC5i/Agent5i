"""
LangGraph StateGraph for the planner chat pipeline.

6-node topology:
  input_node → conversation_analyzer → update_tracker → response_generator → output_node
                                    ↘ (early_exit) → output_node
  input_node → (force_generate) → blueprint_generator → output_node
"""

from __future__ import annotations

import logging
from typing import Any

from langgraph.graph import END, StateGraph

from planner.services.chat_graph.blueprint_generator import blueprint_generator
from planner.services.chat_graph.conversation_analyzer import conversation_analyzer
from planner.services.chat_graph.io_nodes import input_node, output_node
from planner.services.chat_graph.response_generator import response_generator
from planner.services.chat_graph.tracker_node import update_tracker
from planner.services.chat_graph.state import ChatPipelineState

logger = logging.getLogger(__name__)


def route_by_phase(state: Any) -> str:
    route = state.route if hasattr(state, "route") else state.get("route", "")
    if route == "force_generate":
        return "force_generate"
    return "default"


def route_after_analyze(state: Any) -> str:
    route = state.route if hasattr(state, "route") else state.get("route", "")
    if route == "early_exit":
        return "early_exit"
    if route == "generate":
        return "generate"
    return "continue"


def build_chat_pipeline_graph():
    """Construct and compile the 6-node chat pipeline LangGraph."""
    graph = StateGraph(ChatPipelineState)

    graph.add_node("input_node", input_node)
    graph.add_node("conversation_analyzer", conversation_analyzer)
    graph.add_node("update_tracker", update_tracker)
    graph.add_node("response_generator", response_generator)
    graph.add_node("blueprint_generator", blueprint_generator)
    graph.add_node("output_node", output_node)

    graph.set_entry_point("input_node")

    graph.add_conditional_edges(
        "input_node",
        route_by_phase,
        {
            "force_generate": "blueprint_generator",
            "default": "conversation_analyzer",
        },
    )

    graph.add_conditional_edges(
        "conversation_analyzer",
        route_after_analyze,
        {
            "early_exit": "output_node",
            "generate": "blueprint_generator",
            "continue": "update_tracker",
        },
    )

    graph.add_edge("update_tracker", "response_generator")
    graph.add_edge("response_generator", "output_node")
    graph.add_edge("blueprint_generator", "output_node")
    graph.add_edge("output_node", END)

    compiled = graph.compile()
    logger.info("Planner chat pipeline LangGraph compiled (6-node)")
    return compiled


# Lazy singleton
_chat_pipeline_graph = None


def get_chat_pipeline_graph():
    global _chat_pipeline_graph
    if _chat_pipeline_graph is None:
        _chat_pipeline_graph = build_chat_pipeline_graph()
    return _chat_pipeline_graph
