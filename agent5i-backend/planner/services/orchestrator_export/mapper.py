"""Transform a validated Reimagined blueprint into an Orchestrator Recipe
``workflow`` dict ({"nodes": [...], "edges": [...]}).

Node/edge shapes here mirror workflow_chat.services.workflow_service.py's
add_agent_node / add_tool_node / connect_nodes exactly (verified by reading
that module directly) rather than the auto-connecting builder methods
themselves, since those methods always chain a new node to the previous one
by step order - a linear-chain assumption that does not hold for a Reimagined
blueprint's branching/fan-out topology. Edges here are wired explicitly from
the blueprint's own graph instead.

Decision-node branches are mapped onto the Orchestrator's real ``interrupt``
flag (a human-in-the-loop execution pause, WorkflowEngine.execute_step,
recipes/services.py:531) rather than invented conditional-branching schema
the execution engine does not implement - see the package-level design notes
in the project's Planner -> Orchestrator Export plan for the reasoning.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from planner.services.reimagination.graph_utils import topological_levels

from .catalog_diff import CatalogDiffReport

logger = logging.getLogger(__name__)

DEFAULT_NODE_WIDTH = 280
DEFAULT_NODE_HEIGHT = 96

_UNRESOLVED_PREFIX = "[UNRESOLVED — no matching agent/tool found] "
_MANUAL_STEP_PREFIX = "[MANUAL STEP — not automated] "

# Dummy defaults for nodes whose source data is empty, so the exported recipe
# is immediately runnable via the Orchestrator "Test" feature. Shapes mirror
# workflow_chat.services.workflow_service.WorkflowService.add_agent_node /
# add_tool_node so exported nodes are indistinguishable from ones authored in
# workflow_chat itself.
_DEFAULT_MODEL_INPUT_PARAM: Dict[str, Any] = {
    "name": "model",
    "input": "gpt-5.1-chat",
    "title": "LLM Model",
    "values": ["gpt-5.1-chat", "gpt-4o", "gpt-4o-mini", "gpt-4.1"],
    "field_type": "dropdown",
}
_DEFAULT_AGENT_OUTPUT_TYPE: Dict[str, Any] = {
    "outputKey": "output",
    "outputKeyType": "str",
    "outputDescription": "The agent's response",
}
_DEFAULT_TOOL_INPUT_PARAM: Dict[str, Any] = {
    "name": "input",
    "input": "",
    "title": "Input",
    "field_type": "text",
    "description": "Input for the tool",
    "placeholder": "Enter input or use #N to reference previous step",
}
_DEFAULT_OUTPUT_PARAM: Dict[str, Any] = {
    "name": "output",
    "type": "str",
    "description": "Default output produced by this step",
}
_DUMMY_PROMPT_PREFIX = "[DUMMY SYSTEM PROMPT — replace before running in production] "


def _ensure_model_input_param(input_params: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    params = list(input_params or [])
    if any(isinstance(p, dict) and p.get("name") == "model" for p in params):
        return params
    return [copy.deepcopy(_DEFAULT_MODEL_INPUT_PARAM), *params]


def _ensure_tool_input_param(input_params: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    params = list(input_params or [])
    if params:
        return params
    return [copy.deepcopy(_DEFAULT_TOOL_INPUT_PARAM)]


def _ensure_output_params(output_params: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    params = list(output_params or [])
    if params:
        return params
    return [copy.deepcopy(_DEFAULT_OUTPUT_PARAM)]


def _ensure_output_type(output_type: Optional[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    entries = list(output_type or [])
    if entries:
        return entries
    return [copy.deepcopy(_DEFAULT_AGENT_OUTPUT_TYPE)]


def _build_dummy_system_prompt(node: Dict[str, Any], catalog_entry: Optional[Dict[str, Any]] = None) -> str:
    name = node.get("name") or node.get("label") or node.get("id") or "this agent"
    description = (
        node.get("description")
        or (catalog_entry.get("description") if catalog_entry else None)
        or ""
    ).strip()
    tail = f" {description}" if description else ""
    return (
        f"{_DUMMY_PROMPT_PREFIX}You are {name}, an assistant embedded in an "
        f"exported Planner workflow.{tail} Respond helpfully to the user "
        f"request using the inputs provided."
    )


@dataclass
class DecisionMapping:
    node_id: str
    node_name: str
    branches: List[str]
    strategy: str = "interrupt_gate"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_name": self.node_name,
            "branches": self.branches,
            "strategy": self.strategy,
        }


@dataclass
class LoopMapping:
    node_id: str
    node_name: str
    loops_back_to: str
    strategy: str = "interrupt_gate"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_name": self.node_name,
            "loops_back_to": self.loops_back_to,
            "strategy": self.strategy,
        }


@dataclass
class MappingResult:
    workflow: Dict[str, Any]
    warnings: List[Dict[str, Any]] = field(default_factory=list)
    decision_nodes_mapped: List[Dict[str, Any]] = field(default_factory=list)
    loop_nodes_mapped: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "workflow": self.workflow,
            "warnings": self.warnings,
            "decision_nodes_mapped": [d for d in self.decision_nodes_mapped],
            "loop_nodes_mapped": [l for l in self.loop_nodes_mapped],
        }


def _is_decision_node(node: Dict[str, Any]) -> bool:
    return bool(node.get("decision_point")) or node.get("type") == "decision"


def _is_bookend(node: Dict[str, Any]) -> bool:
    return node.get("type") in {"input", "output"}


def _merge_multiple_outputs(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]):
    """Collapse extra output nodes into the first one (mirrors
    reimagination.repair_helpers.merge_output_nodes)."""
    output_nodes = [n for n in nodes if n.get("type") == "output"]
    if len(output_nodes) <= 1:
        return nodes, edges

    canonical_id = output_nodes[0]["id"]
    extra_ids = {n["id"] for n in output_nodes[1:]}

    for edge in edges:
        if edge.get("target") in extra_ids:
            edge["target"] = canonical_id

    edges = [e for e in edges if e.get("source") not in extra_ids]
    nodes = [n for n in nodes if n["id"] not in extra_ids]
    return nodes, edges


def _drop_decision_nodes(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> tuple:
    """Remove every decision/gateway node, rewiring predecessors directly to
    branch targets. Each branch target is flagged for an interrupt gate.

    Returns (nodes, edges, interrupt_targets, decision_mappings) where
    interrupt_targets maps node_id -> list of (decision_name, branch_label).
    """
    nodes = list(nodes)
    edges = list(edges)
    interrupt_targets: Dict[str, List[tuple]] = {}
    decision_mappings: List[DecisionMapping] = []

    while True:
        decision_node = next((n for n in nodes if _is_decision_node(n)), None)
        if decision_node is None:
            break

        did = decision_node["id"]
        dname = decision_node.get("name") or decision_node.get("label") or did
        predecessors = [e["source"] for e in edges if e["target"] == did]
        branch_edges = [e for e in edges if e["source"] == did]
        branch_labels = []

        for branch_edge in branch_edges:
            target = branch_edge["target"]
            label = branch_edge.get("condition") or branch_edge.get("label") or "branch"
            branch_labels.append(label)
            interrupt_targets.setdefault(target, []).append((dname, label))
            for pred in predecessors:
                if not any(e["source"] == pred and e["target"] == target for e in edges):
                    edges.append({
                        "id": f"e_{pred}_{target}",
                        "source": pred,
                        "target": target,
                        "label": None,
                        "condition": None,
                    })

        decision_mappings.append(DecisionMapping(node_id=did, node_name=dname, branches=branch_labels))

        nodes = [n for n in nodes if n["id"] != did]
        edges = [e for e in edges if e["source"] != did and e["target"] != did]

    return nodes, edges, interrupt_targets, decision_mappings


def _drop_bookends(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]):
    bookend_ids = {n["id"] for n in nodes if _is_bookend(n)}
    nodes = [n for n in nodes if n["id"] not in bookend_ids]
    edges = [e for e in edges if e["source"] not in bookend_ids and e["target"] not in bookend_ids]
    return nodes, edges


def _lookup_custom_agent_config(matched_kind: str, matched_name: str) -> Dict[str, Any]:
    """Fetch the extra config the catalog payload itself doesn't carry
    (system_prompt / supervisor_config / workers_config / nodes_config)."""
    try:
        if matched_kind == "custom-agent":
            from agents.models import CustomAgent
            obj = CustomAgent.objects.filter(name=matched_name, is_deleted=False).order_by("-created_on").first()
            if obj:
                return {
                    "system_prompt": obj.system_prompt or "",
                    "input_params": obj.input_params or [],
                    "output_params": obj.output_params or [],
                    "rules": obj.rules or [],
                    "tools": obj.tools or [],
                }
        elif matched_kind == "custom-supervisor":
            from agents.models import CustomSupervisorAgent
            obj = CustomSupervisorAgent.objects.filter(name=matched_name, is_deleted=False).order_by("-created_on").first()
            if obj:
                return {
                    "supervisor_config": obj.supervisor_config or {},
                    "workers_config": obj.workers_config or [],
                }
        elif matched_kind == "custom-sequential":
            from agents.models import CustomSequentialAgent
            obj = CustomSequentialAgent.objects.filter(name=matched_name, is_deleted=False).order_by("-created_on").first()
            if obj:
                return {"nodes_config": obj.nodes_config or []}
    except Exception:
        logger.warning(
            "orchestrator_custom_agent_config_lookup_failed matched_kind=%s matched_name=%s",
            matched_kind, matched_name, exc_info=True,
        )
    return {}


_AGENT_KINDS = {"agent", "custom-agent", "custom-supervisor", "custom-sequential"}
_CATALOG_TO_ORCHESTRATOR_AGENT_TYPE = {
    "agent": "standard",
    "custom-agent": "custom-agent",
    "custom-supervisor": "custom-supervisor",
    "custom-sequential": "custom-sequential",
}


def _build_agent_data(node: Dict[str, Any], matched_name: str, matched_kind: str, catalog_entry: Dict[str, Any]) -> Dict[str, Any]:
    extra = _lookup_custom_agent_config(matched_kind, matched_name)
    resolved_input_params = extra.get("input_params", catalog_entry.get("input_params") or [])
    data: Dict[str, Any] = {
        "name": matched_name,
        "type": "agents",
        "agent_type": _CATALOG_TO_ORCHESTRATOR_AGENT_TYPE.get(matched_kind, "standard"),
        "status": "inactive",
        "interrupt": False,
        "is_deleted": False,
        "evaluatorSwitch": False,
        "description": node.get("description") or catalog_entry.get("description") or "",
        "user_input": "",
        "tools": extra.get("tools", []),
        "rules": extra.get("rules", []),
        "input_params": _ensure_model_input_param(resolved_input_params),
        "output_params": extra.get("output_params", catalog_entry.get("output_params") or []),
        "outputType": _ensure_output_type(None),
        "image_url": "",
    }
    if matched_kind == "custom-agent":
        db_prompt = (extra.get("system_prompt") or "").strip()
        data["system_prompt"] = db_prompt or _build_dummy_system_prompt(node, catalog_entry)
    if matched_kind == "custom-supervisor":
        data["supervisor_config"] = extra.get("supervisor_config", {})
        data["workers_config"] = extra.get("workers_config", [])
    if matched_kind == "custom-sequential":
        data["nodes_config"] = extra.get("nodes_config", [])
    return data


def _build_tool_data(node: Dict[str, Any], matched_name: str, catalog_entry: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": matched_name,
        "type": "tools",
        "status": catalog_entry.get("status", "approved"),
        "is_deleted": False,
        "custom_built": False,
        "interrupt": False,
        "user_input": "",
        "description": node.get("description") or catalog_entry.get("description") or "",
        "input_params": _ensure_tool_input_param(catalog_entry.get("input_params")),
        "output_params": _ensure_output_params(catalog_entry.get("output_params")),
        "image_url": catalog_entry.get("image_url", ""),
    }


def _build_placeholder_data(node: Dict[str, Any], intent: str, prefix: str, status: str) -> Dict[str, Any]:
    """Emit a stub node for a blueprint node that has no catalog match.

    Preserves the Planner's own signal about whether the node was supposed to
    be an agent vs a tool so the "agent → agent, tool → tool" invariant holds
    even for unresolved nodes. Users can still flip the kind via the frontend
    override picker before confirming.
    """
    name = node.get("name") or node.get("label") or node.get("id")
    description = f"{prefix}{node.get('description') or ''}".strip()

    if intent == "agent":
        return {
            "name": name,
            "type": "agents",
            "agent_type": "custom-agent",
            "status": status,
            "interrupt": False,
            "is_deleted": False,
            "evaluatorSwitch": False,
            "description": description,
            "user_input": "",
            "tools": [],
            "rules": [],
            "input_params": [copy.deepcopy(_DEFAULT_MODEL_INPUT_PARAM)],
            "output_params": [],
            "outputType": _ensure_output_type(None),
            "image_url": "",
            "system_prompt": _build_dummy_system_prompt(node),
        }

    return {
        "name": name,
        "type": "tools",
        "status": status,
        "is_deleted": False,
        "custom_built": False,
        "interrupt": False,
        "user_input": "",
        "description": description,
        "input_params": [copy.deepcopy(_DEFAULT_TOOL_INPUT_PARAM)],
        "output_params": [copy.deepcopy(_DEFAULT_OUTPUT_PARAM)],
        "image_url": "",
    }


def map_blueprint_to_workflow(
    blueprint: Dict[str, Any],
    catalog_diff: CatalogDiffReport,
    catalog_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    back_edges: Optional[List[Dict[str, Any]]] = None,
) -> MappingResult:
    catalog_overrides = catalog_overrides or {}
    back_edges = back_edges or []
    nodes = copy.deepcopy(blueprint.get("nodes") or [])
    edges = copy.deepcopy(blueprint.get("edges") or [])
    logger.info(
        "orchestrator_mapping_started blueprint_node_count=%d blueprint_edge_count=%d override_count=%d back_edge_count=%d",
        len(nodes), len(edges), len(catalog_overrides), len(back_edges),
    )

    nodes, edges = _merge_multiple_outputs(nodes, edges)

    # --- handle back-edges (loops) -------------------------------------------
    loop_nodes_map: Dict[str, LoopMapping] = {}
    if back_edges:
        back_edge_ids = {(e.get("source"), e.get("target")) for e in back_edges}
        for back_edge in back_edges:
            src_id = back_edge.get("source")
            tgt_id = back_edge.get("target")
            src_node = next((n for n in nodes if n["id"] == src_id), None)
            tgt_node = next((n for n in nodes if n["id"] == tgt_id), None)
            if src_node and tgt_node:
                src_name = src_node.get("name") or src_node.get("label") or src_id
                tgt_name = tgt_node.get("name") or tgt_node.get("label") or tgt_id
                loop_nodes_map[src_id] = LoopMapping(
                    node_id=src_id,
                    node_name=src_name,
                    loops_back_to=tgt_name,
                )
        # Remove back-edges from the graph
        edges = [e for e in edges if (e.get("source"), e.get("target")) not in back_edge_ids]

    nodes, edges, interrupt_targets, decision_mappings = _drop_decision_nodes(nodes, edges)
    nodes, edges = _drop_bookends(nodes, edges)

    warnings: List[Dict[str, Any]] = []
    for mapping in decision_mappings:
        warnings.append({
            "code": "DECISION_MAPPED_TO_INTERRUPT",
            "message": (
                f"Decision point '{mapping.node_name}' has no automatic execution-time "
                "branching in the Orchestrator today. Each branch now pauses for manual "
                "approval (interrupt) - when running this workflow, resume only the "
                "branch(es) that should proceed for that execution and leave the others "
                "un-resumed."
            ),
            "node_id": mapping.node_id,
        })

    for mapping in loop_nodes_map.values():
        warnings.append({
            "code": "LOOP_MAPPED_TO_INTERRUPT",
            "message": (
                f"Node '{mapping.node_name}' has a loop back to '{mapping.loops_back_to}'. "
                "The loop is paused at this point for manual decision: resume to repeat the loop, "
                "or proceed to skip the loop."
            ),
            "node_id": mapping.node_id,
        })

    # --- assign fresh, dense, sequential numeric ids -----------------------
    levels = topological_levels(nodes, edges)
    ordered_nodes = sorted(
        nodes,
        key=lambda n: (levels.get(n["id"], 0), (n.get("position") or {}).get("x", 0), n["id"]),
    )
    old_to_new_id = {n["id"]: str(i + 1) for i, n in enumerate(ordered_nodes)}

    workflow_nodes: List[Dict[str, Any]] = []
    for step, node in enumerate(ordered_nodes, start=1):
        old_id = node["id"]
        new_id = old_to_new_id[old_id]
        matched = catalog_diff.matched_entry_for(old_id)
        override = catalog_overrides.get(old_id)

        if override:
            data = (
                _build_agent_data(node, override["name"], override["kind"], override.get("catalog_entry") or {})
                if override.get("kind") in _AGENT_KINDS
                else _build_tool_data(node, override["name"], override.get("catalog_entry") or {})
            )
        elif matched:
            data = (
                _build_agent_data(node, matched.matched_name, matched.matched_kind, matched.catalog_entry)
                if matched.matched_kind in _AGENT_KINDS
                else _build_tool_data(node, matched.matched_name, matched.catalog_entry)
            )
        else:
            unmatched = next((u for u in catalog_diff.unmatched if u.node_id == old_id), None)
            blocking = unmatched.blocking if unmatched else False
            intent = catalog_diff.intent_for(old_id)
            data = _build_placeholder_data(
                node,
                intent,
                _UNRESOLVED_PREFIX if blocking else _MANUAL_STEP_PREFIX,
                "inactive",
            )

        if str(data.get("system_prompt", "")).startswith(_DUMMY_PROMPT_PREFIX):
            warnings.append({
                "code": "SYSTEM_PROMPT_DUMMY_INJECTED",
                "message": (
                    f"Node '{data.get('name')}' has no source system prompt; a "
                    "placeholder prompt was injected so the Orchestrator Test "
                    "feature can run. Replace it before running in production."
                ),
                "node_id": new_id,
            })

        data["id"] = int(new_id)
        data["step"] = step
        if old_id in interrupt_targets:
            decision_name, branch_label = interrupt_targets[old_id][0]
            data["interrupt"] = True
            data["description"] = (
                f"[DECISION POINT — originally branch '{branch_label}' of '{decision_name}'] "
                f"{data.get('description', '')}"
            ).strip()
        if old_id in loop_nodes_map:
            loop_mapping = loop_nodes_map[old_id]
            data["interrupt"] = True
            data["description"] = (
                f"[LOOP GATE — resume to loop back to '{loop_mapping.loops_back_to}', proceed to skip] "
                f"{data.get('description', '')}"
            ).strip()

        workflow_nodes.append({
            "id": new_id,
            "type": "custom",
            "position": node.get("position") or {"x": 0, "y": 0},
            "measured": {"width": DEFAULT_NODE_WIDTH, "height": DEFAULT_NODE_HEIGHT},
            "dragging": False,
            "selected": False,
            "data": data,
        })

    workflow_edges: List[Dict[str, Any]] = []
    seen_pairs = set()
    for edge in edges:
        src = old_to_new_id.get(edge.get("source"))
        tgt = old_to_new_id.get(edge.get("target"))
        if not src or not tgt or (src, tgt) in seen_pairs:
            continue
        seen_pairs.add((src, tgt))
        workflow_edges.append({
            "id": f"xy-edge__{src}a-{tgt}b",
            "type": "custom-edge",
            "source": src,
            "target": tgt,
            "sourceHandle": "a",
            "targetHandle": "b",
            "animated": True,
            "selected": False,
        })

    result = MappingResult(
        workflow={"nodes": workflow_nodes, "edges": workflow_edges},
        warnings=warnings,
        decision_nodes_mapped=[m.to_dict() for m in decision_mappings],
        loop_nodes_mapped=[m.to_dict() for m in loop_nodes_map.values()],
    )
    logger.info(
        "orchestrator_mapping_completed workflow_node_count=%d workflow_edge_count=%d warning_count=%d decision_mapping_count=%d loop_mapping_count=%d unresolved_count=%d",
        len(workflow_nodes), len(workflow_edges), len(warnings),
        len(decision_mappings), len(loop_nodes_map),
        sum(1 for node in workflow_nodes if str(node.get("data", {}).get("description", "")).startswith(_UNRESOLVED_PREFIX)),
    )
    return result
