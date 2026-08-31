"""
Enrich toolkit tool schemas with user-specific Vault file dropdown options.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

VAULT_TOOL_NAMES = frozenset({"VaultFileTool"})
VAULT_PARAM_NAME = "file_name"


def workflow_contains_vault_tool(workflow: Optional[Dict[str, Any]]) -> bool:
    """True if any canvas node is a Vault file tool (used to skip Azure listing)."""
    if not workflow:
        return False
    nodes = workflow.get("nodes")
    if not isinstance(nodes, list):
        return False
    for node in nodes:
        if not isinstance(node, dict):
            continue
        data = node.get("data")
        if isinstance(data, dict) and data.get("name") in VAULT_TOOL_NAMES:
            return True
    return False


def build_vault_dropdown_values(user_id: int) -> List[str]:
    """
    Build dropdown option strings for the Vault file picker.

    Same ordering as the list API: each entry is ``blob_name`` when present,
    otherwise ``name`` (basename). This matches other toolkit dropdowns in this
    project (e.g. model ``values`` are plain strings, not ``{label, value}``),
    so canvas / agent UIs that map ``values`` to select options do not break.

    ``VaultFileTool`` accepts display names, blob paths, or values from this list.
    """
    from user_files.azure_storage import list_user_files

    try:
        files = list_user_files(user_id)
    except Exception as e:
        logger.warning("Vault file list failed for user %s: %s", user_id, e)
        return []

    out: List[str] = []
    for f in files:
        name = (f.get("name") or "").strip()
        blob = (f.get("blob_name") or "").strip()
        value = blob or name
        if value:
            out.append(value)
    return out


def enrich_vault_tool_input_params(
    tool_name: str,
    input_params: List[dict],
    user_id: int,
    vault_dropdown_values: Optional[List[str]] = None,
) -> List[dict]:
    """
    Return a copy of input_params with per-user ``values`` on ``file_name``.

    The Tool row is expected to define ``file_name`` (dropdown shell, empty values,
    copy from DB); this only fills options or falls back to a text field when none.

    When ``vault_dropdown_values`` is provided (e.g. prefetched once per HTTP request),
    Azure is not queried again for this tool.
    """
    if tool_name not in VAULT_TOOL_NAMES:
        return input_params
    params = copy.deepcopy(input_params) if input_params else []
    if vault_dropdown_values is not None:
        values = vault_dropdown_values
    else:
        values = build_vault_dropdown_values(user_id)
    for p in params:
        if p.get("name") != VAULT_PARAM_NAME:
            continue
        p.setdefault("required", False)
        if values:
            p["field_type"] = "dropdown"
            p["values"] = values
        else:
            # Empty dropdowns break many select components; use text until files exist.
            p["field_type"] = "text"
            p.pop("values", None)
            p.setdefault(
                "placeholder",
                "Upload files in Vault, or enter blob path / file name",
            )
        break
    return params


def apply_vault_tool_enrichment_to_workflow(
    workflow: Optional[Dict[str, Any]],
    user_id: Optional[int],
    vault_dropdown_values: Optional[List[str]] = None,
) -> None:
    """
    Refresh Vault file dropdown options on Vault tool nodes.

    Saved workflows embed ``input_params`` (including dropdown ``values``) from the time
    of save; without this pass, the recipe API returns stale file lists until the node is
    re-created from the tools catalog (which already applies per-user enrichment).

    Pass ``vault_dropdown_values`` when listing many recipes so Azure is queried at most
    once per request. When omitted, a single in-workflow fetch is used if any Vault node
    exists.
    """
    if user_id is None or not workflow:
        return
    nodes = workflow.get("nodes")
    if not isinstance(nodes, list):
        return

    if vault_dropdown_values is not None:
        cached = vault_dropdown_values
    else:
        if not workflow_contains_vault_tool(workflow):
            return
        cached = build_vault_dropdown_values(user_id)

    for node in nodes:
        if not isinstance(node, dict):
            continue
        data = node.get("data")
        if not isinstance(data, dict):
            continue
        apply_vault_tool_enrichment_to_serialized_tool(data, user_id, cached)


def apply_vault_tool_enrichment_to_serialized_tool(
    tool_dict: Dict[str, Any],
    user_id: Optional[int],
    vault_dropdown_values: Optional[List[str]] = None,
) -> None:
    """
    Mutates ``tool_dict`` (e.g. ToolSerializer.data): merges hub input schema when empty,
    then attaches Vault dropdown values for VaultFileTool.
    No-op when ``user_id`` is None (e.g. anonymous catalog).
    """
    if user_id is None:
        return
    name = tool_dict.get("name")
    if name not in VAULT_TOOL_NAMES:
        return
    params = tool_dict.get("input_params") or []
    if not params:
        from hub.core.toolkit.toolkit import get_tool_input_params_from_hub

        params = get_tool_input_params_from_hub(name) or []
    tool_dict["input_params"] = enrich_vault_tool_input_params(
        name, list(params), user_id, vault_dropdown_values
    )
