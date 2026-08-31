"""
Runtime overrides for recipe workflow JSON (nodes/edges) without mutating DB rows.
Used by ExecuteRecipe (e.g. orchestration webhook) via ``node_overrides``.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any

# Keys allowed on each object inside ``node_overrides`` (strict validation).
ALLOWED_NODE_OVERRIDE_KEYS = frozenset(
    {
        "step",
        "node_id",
        "input_params",
        "user_input",
        "supervisor_input_variables",
        "workers",
        "sequential_nodes",
    }
)

# Orchestration multipart ``file_placements`` entries (webhook).
ORCHESTRATION_FILE_PLACEMENT_KEYS = frozenset(
    {"file_field", "input_param", "step", "node_id"}
)


class WorkflowOverridesValidationError(ValueError):
    """Invalid ``node_overrides`` payload."""


def _normalize_step(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def merge_file_blob_into_node_overrides(
    node_overrides: list[dict[str, Any]] | None,
    *,
    step: Any,
    node_id: Any,
    input_param: str,
    blob_name: str,
) -> list[dict[str, Any]]:
    """
    Return a new ``node_overrides`` list with ``blob_name`` applied to ``input_param``
    for the override entry matching ``step`` and/or ``node_id`` (same rules as
    ``apply_workflow_input_overrides`` targeting). If no entry matches, appends a
    minimal override ``{step?, node_id?, input_params: {input_param: blob_name}}``.
    """
    nv = copy.deepcopy(node_overrides) if node_overrides is not None else []
    if not isinstance(nv, list):
        raise ValueError("node_overrides must be a list")

    step_val = _normalize_step(step)
    node_id_val = str(node_id).strip() if node_id is not None and str(node_id).strip() else None

    def _matches(ov: Mapping[str, Any]) -> bool:
        if not isinstance(ov, dict):
            return False
        if step_val is not None and node_id_val is not None:
            return (
                _normalize_step(ov.get("step")) == step_val
                and str(ov.get("node_id", "")) == node_id_val
            )
        if step_val is not None:
            return _normalize_step(ov.get("step")) == step_val
        if node_id_val is not None:
            return str(ov.get("node_id", "")) == node_id_val
        return False

    for ov in nv:
        if not _matches(ov):
            continue
        ip = ov.get("input_params")
        if ip is None:
            ov["input_params"] = {}
            ip = ov["input_params"]
        if not isinstance(ip, dict):
            raise ValueError("existing override input_params must be an object")
        ip[input_param] = blob_name
        return nv

    new_entry: dict[str, Any] = {"input_params": {input_param: blob_name}}
    if step_val is not None:
        new_entry["step"] = step_val
    if node_id_val is not None:
        new_entry["node_id"] = node_id_val
    nv.append(new_entry)
    return nv


def _find_node_index(
    nodes: Sequence[Mapping[str, Any]],
    *,
    step: int | None,
    node_id: str | None,
) -> int | None:
    if node_id is not None:
        nid = str(node_id)
        for i, node in enumerate(nodes):
            if str(node.get("id", "")) == nid:
                return i
    if step is not None:
        for i, node in enumerate(nodes):
            st = _normalize_step((node.get("data") or {}).get("step"))
            if st is not None and st == step:
                return i
    return None


def _merge_dict_into_input_params(input_params: Any, updates: Mapping[str, Any]) -> None:
    if not isinstance(input_params, list) or not updates:
        return
    for item in input_params:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if name in updates:
            item["input"] = updates[name]


def _merge_input_variables_list(config_vars: Any, payload_vars: Mapping[str, Any]) -> None:
    if not payload_vars or not isinstance(config_vars, list):
        return
    for var in config_vars:
        if not isinstance(var, dict):
            continue
        var_name = var.get("name", "")
        if var_name in payload_vars:
            var["input"] = payload_vars[var_name]


def _ensure_supervisor_input_variables(supervisor_config: dict[str, Any]) -> list[dict[str, Any]]:
    if "input_params" in supervisor_config and "input_variables" not in supervisor_config:
        iv = supervisor_config.pop("input_params", [])
        supervisor_config["input_variables"] = iv
    iv = supervisor_config.get("input_variables")
    if iv is None:
        supervisor_config["input_variables"] = []
        return supervisor_config["input_variables"]
    if not isinstance(iv, list):
        raise WorkflowOverridesValidationError("supervisor_config.input_variables must be a list")
    return iv


def apply_workflow_input_overrides(
    workflow: Mapping[str, Any],
    node_overrides: Any,
) -> dict[str, Any]:
    """
    Return a deep-copied workflow with per-node runtime patches applied.

    ``node_overrides`` must be a list of dicts. Each dict must include either
    ``step`` (int) or ``node_id`` (str) to select a node. Optional patch keys:
    ``input_params`` (name -> value), ``user_input`` (str),
    ``supervisor_input_variables`` (name -> value for supervisor_config.input_variables),
    ``workers`` ({worker_name: {var: value}} for workers_config[].input_variables),
    ``sequential_nodes`` ({node_name: {var: value}} for nodes_config[].input_variables).

    Raises WorkflowOverridesValidationError on invalid payload or unknown step/node_id.
    """
    if not isinstance(workflow, dict):
        raise WorkflowOverridesValidationError("workflow must be a JSON object")

    out = copy.deepcopy(dict(workflow))
    nodes = out.get("nodes")
    if not isinstance(nodes, list):
        raise WorkflowOverridesValidationError("workflow.nodes must be a list")

    if node_overrides is None:
        return out

    if not isinstance(node_overrides, list):
        raise WorkflowOverridesValidationError("node_overrides must be a list")

    for idx, override in enumerate(node_overrides):
        if not isinstance(override, dict):
            raise WorkflowOverridesValidationError(f"node_overrides[{idx}] must be an object")

        unknown = set(override.keys()) - ALLOWED_NODE_OVERRIDE_KEYS
        if unknown:
            raise WorkflowOverridesValidationError(
                f"node_overrides[{idx}] has unknown keys: {sorted(unknown)}"
            )

        step = _normalize_step(override.get("step"))
        node_id = override.get("node_id")
        if node_id is not None and not isinstance(node_id, str):
            node_id = str(node_id)
        if step is None and node_id is None:
            raise WorkflowOverridesValidationError(
                f"node_overrides[{idx}] requires 'step' or 'node_id'"
            )

        node_index = _find_node_index(nodes, step=step, node_id=node_id)
        if node_index is None:
            available = sorted(
                {
                    _normalize_step((n.get("data") or {}).get("step"))
                    for n in nodes
                    if _normalize_step((n.get("data") or {}).get("step")) is not None
                }
            )
            raise WorkflowOverridesValidationError(
                f"No workflow node found for step={step!r} node_id={node_id!r} "
                f"(available steps: {available})"
            )

        node = nodes[node_index]
        data = node.get("data")
        if not isinstance(data, dict):
            raise WorkflowOverridesValidationError(
                f"node_overrides[{idx}] target node has invalid data"
            )

        if "input_params" in override and override["input_params"] is not None:
            ip = override["input_params"]
            if not isinstance(ip, dict):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}].input_params must be an object (param name -> value)"
                )
            _merge_dict_into_input_params(data.get("input_params"), ip)

        if "user_input" in override and override["user_input"] is not None:
            ui = override["user_input"]
            if not isinstance(ui, str):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}].user_input must be a string"
                )
            data["user_input"] = ui

        if override.get("supervisor_input_variables"):
            siv = override["supervisor_input_variables"]
            if not isinstance(siv, dict):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}].supervisor_input_variables must be an object"
                )
            sup = data.get("supervisor_config")
            if not isinstance(sup, dict):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}]: node has no supervisor_config; "
                    "cannot apply supervisor_input_variables"
                )
            iv_list = _ensure_supervisor_input_variables(sup)
            _merge_input_variables_list(iv_list, siv)

        if override.get("workers"):
            wmap = override["workers"]
            if not isinstance(wmap, dict):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}].workers must be an object"
                )
            wcfg = data.get("workers_config")
            if not isinstance(wcfg, list):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}]: node has no workers_config; cannot apply workers"
                )
            for wname, wvars in wmap.items():
                if not isinstance(wvars, dict):
                    raise WorkflowOverridesValidationError(
                        f"node_overrides[{idx}].workers[{wname!r}] must be an object"
                    )
                found = False
                for worker in wcfg:
                    if not isinstance(worker, dict):
                        continue
                    if worker.get("name") != wname:
                        continue
                    found = True
                    w_iv = worker.get("input_variables")
                    if not isinstance(w_iv, list):
                        worker["input_variables"] = []
                        w_iv = worker["input_variables"]
                    _merge_input_variables_list(w_iv, wvars)
                    break
                if not found:
                    names = [w.get("name") for w in wcfg if isinstance(w, dict)]
                    raise WorkflowOverridesValidationError(
                        f"node_overrides[{idx}]: no worker named {wname!r} (have: {names})"
                    )

        if override.get("sequential_nodes"):
            smap = override["sequential_nodes"]
            if not isinstance(smap, dict):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}].sequential_nodes must be an object"
                )
            ncfg = data.get("nodes_config")
            if not isinstance(ncfg, list):
                raise WorkflowOverridesValidationError(
                    f"node_overrides[{idx}]: node has no nodes_config; cannot apply sequential_nodes"
                )
            for nname, nvars in smap.items():
                if not isinstance(nvars, dict):
                    raise WorkflowOverridesValidationError(
                        f"node_overrides[{idx}].sequential_nodes[{nname!r}] must be an object"
                    )
                found = False
                for seq_node in ncfg:
                    if not isinstance(seq_node, dict):
                        continue
                    if seq_node.get("name") != nname:
                        continue
                    found = True
                    n_iv = seq_node.get("input_variables")
                    if not isinstance(n_iv, list):
                        seq_node["input_variables"] = []
                        n_iv = seq_node["input_variables"]
                    _merge_input_variables_list(n_iv, nvars)
                    break
                if not found:
                    names = [n.get("name") for n in ncfg if isinstance(n, dict)]
                    raise WorkflowOverridesValidationError(
                        f"node_overrides[{idx}]: no sequential node named {nname!r} (have: {names})"
                    )

    return out


def _param_schema_entry(p: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "name": p.get("name", ""),
        "title": p.get("title", ""),
        "field_type": p.get("field_type", "text"),
        "required": p.get("required", True),
        "placeholder": p.get("placeholder", ""),
    }


def build_orchestration_schema_from_workflow(workflow: Mapping[str, Any]) -> dict[str, Any]:
    """
    Sanitized per-node input schema for discovery (no secret ``input`` values).
    """
    if not isinstance(workflow, dict):
        return {"nodes": [], "error": "workflow must be an object"}

    nodes_out: list[dict[str, Any]] = []
    for node in workflow.get("nodes") or []:
        if not isinstance(node, dict):
            continue
        nd = node.get("data") or {}
        if not isinstance(nd, dict):
            continue

        entry: dict[str, Any] = {
            "node_id": node.get("id"),
            "step": nd.get("step"),
            "name": nd.get("name"),
            "type": nd.get("type"),
            "agent_type": nd.get("agent_type"),
            "input_params": [
                _param_schema_entry(p)
                for p in (nd.get("input_params") or [])
                if isinstance(p, dict)
            ],
        }

        sup = nd.get("supervisor_config")
        if isinstance(sup, dict):
            iv = sup.get("input_variables") or sup.get("input_params") or []
            if isinstance(iv, list):
                entry["supervisor_input_variables"] = [
                    _param_schema_entry(v) for v in iv if isinstance(v, dict)
                ]

        wcfg = nd.get("workers_config")
        if isinstance(wcfg, list):
            workers: dict[str, list[dict[str, Any]]] = {}
            for w in wcfg:
                if not isinstance(w, dict):
                    continue
                wn = w.get("name") or "worker"
                w_iv = w.get("input_variables") or []
                if isinstance(w_iv, list):
                    workers[wn] = [_param_schema_entry(v) for v in w_iv if isinstance(v, dict)]
            if workers:
                entry["workers_input_variables"] = workers

        ncfg = nd.get("nodes_config")
        if isinstance(ncfg, list):
            seq: dict[str, list[dict[str, Any]]] = {}
            for n in ncfg:
                if not isinstance(n, dict):
                    continue
                nn = n.get("name") or "node"
                n_iv = n.get("input_variables") or []
                if isinstance(n_iv, list):
                    seq[nn] = [_param_schema_entry(v) for v in n_iv if isinstance(v, dict)]
            if seq:
                entry["sequential_nodes_input_variables"] = seq

        nodes_out.append(entry)

    return {"nodes": nodes_out}
