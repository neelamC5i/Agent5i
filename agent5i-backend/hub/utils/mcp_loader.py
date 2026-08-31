"""
Shared MCP configuration loading and filtered tool resolution.

Uses per-server ``tools`` lists in mcp_config.json to resolve tool names to servers
without spawning every MCP subprocess at agent startup.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)


def _mcp_client_class():
    from langchain_mcp_adapters.client import MultiServerMCPClient

    return MultiServerMCPClient

_PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_MCP_CONFIG_PATH = os.path.join(_PROJECT_ROOT, "hub", "core", "config", "mcp_config.json")

# Keys in mcp_config.json that must not be passed to MultiServerMCPClient
MCP_CLIENT_STRIP_KEYS = frozenset({"system_prompt_hint", "tools"})


def get_project_root() -> str:
    return _PROJECT_ROOT


def load_mcp_config(config_path: str = DEFAULT_MCP_CONFIG_PATH) -> Dict[str, Any]:
    """Load MCP server configuration and resolve stdio script paths to absolute paths."""
    try:
        if not os.path.isabs(config_path):
            config_path = os.path.join(_PROJECT_ROOT, config_path)

        if not os.path.exists(config_path):
            logger.warning("MCP config file not found at %s.", config_path)
            return {}

        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        for server_cfg in config.values():
            if not isinstance(server_cfg, dict):
                continue
            if server_cfg.get("transport") == "stdio" and "args" in server_cfg:
                server_cfg["args"] = [
                    os.path.join(_PROJECT_ROOT, arg) if not os.path.isabs(arg) else arg
                    for arg in server_cfg["args"]
                ]

        logger.info("Loaded MCP configuration from %s", config_path)
        return config
    except Exception as exc:
        logger.error("Failed to load MCP config: %s", exc)
        return {}


def mcp_config_for_client(mcp_config: Dict[str, Any]) -> Dict[str, Any]:
    """Drop metadata-only keys before passing config to MultiServerMCPClient."""
    cleaned: Dict[str, Any] = {}
    for server_key, server_cfg in mcp_config.items():
        if not isinstance(server_cfg, dict):
            cleaned[server_key] = server_cfg
            continue
        cleaned[server_key] = {
            key: value for key, value in server_cfg.items() if key not in MCP_CLIENT_STRIP_KEYS
        }
    return cleaned


def build_tool_to_servers_map(mcp_config_raw: Dict[str, Any]) -> Dict[str, List[str]]:
    """Map MCP tool name -> list of server keys that expose that tool."""
    tool_to_servers: Dict[str, List[str]] = {}
    for server_key, server_cfg in mcp_config_raw.items():
        if not isinstance(server_cfg, dict):
            continue
        for tool_name in server_cfg.get("tools") or []:
            if not tool_name:
                continue
            tool_to_servers.setdefault(str(tool_name), []).append(server_key)
    return tool_to_servers


def resolve_servers_for_tool_names(
    tool_names: List[str],
    mcp_config_raw: Dict[str, Any],
) -> Tuple[Set[str], Set[str]]:
    """
    Resolve requested tool names to MCP server keys using config ``tools`` lists.

    Returns:
        (server_keys, unmapped_tool_names)
    """
    tool_to_servers = build_tool_to_servers_map(mcp_config_raw)
    servers: Set[str] = set()
    unmapped: Set[str] = set()

    for name in tool_names:
        server_list = tool_to_servers.get(name)
        if server_list:
            servers.update(server_list)
        else:
            unmapped.add(name)

    return servers, unmapped


def parse_requested_mcp_items(
    requested_items: Any,
    mcp_config_raw: Dict[str, Any],
    parse_literal: Optional[Callable[[Any, Any], Any]] = None,
) -> Tuple[List[str], List[str]]:
    """
    Split requested MCP items into server names and tool names.

    ``parse_literal`` is optional; when provided it is used to parse stringified lists.
    """
    if isinstance(requested_items, str):
        if parse_literal is not None:
            requested_items = parse_literal(requested_items, [])
        else:
            try:
                requested_items = json.loads(requested_items)
            except (json.JSONDecodeError, ValueError):
                requested_items = [i.strip() for i in requested_items.split(",") if i.strip()]

    if not requested_items:
        return [], []

    server_names: List[str] = []
    tool_names: List[str] = []
    for item in requested_items:
        if item in mcp_config_raw:
            server_names.append(item)
        else:
            tool_names.append(item)
    return server_names, tool_names


def normalize_mcp_tool_name(tool: Any) -> str:
    name = getattr(tool, "name", None) or getattr(tool, "__name__", "") or ""
    return str(name)


def _dedupe_tools_by_name(tools: List[Any]) -> List[Any]:
    combined: List[Any] = []
    seen: Set[str] = set()
    for tool in tools:
        name = normalize_mcp_tool_name(tool)
        if name:
            if name in seen:
                continue
            seen.add(name)
        combined.append(tool)
    return combined


async def load_mcp_tools_filtered(
    mcp_config_raw: Dict[str, Any],
    requested_items: Any,
    *,
    parse_literal: Optional[Callable[[Any, Any], Any]] = None,
) -> Tuple[List[Any], Set[str]]:
    """
    Load MCP tools for the requested servers and/or tool names.

    Returns:
        (tools, loaded_server_keys)
    """
    mcp_config = mcp_config_for_client(mcp_config_raw)
    if not mcp_config:
        return [], set()

    MultiServerMCPClient = _mcp_client_class()

    if not requested_items:
        client = MultiServerMCPClient(mcp_config)
        tools = await client.get_tools()
        return tools, set(mcp_config.keys())

    server_names, tool_names = parse_requested_mcp_items(
        requested_items, mcp_config_raw, parse_literal=parse_literal
    )

    loaded_server_keys: Set[str] = set()
    combined_tools: List[Any] = []

    if server_names:
        server_cfg = {name: mcp_config[name] for name in server_names if name in mcp_config}
        if server_cfg:
            server_tools = await MultiServerMCPClient(server_cfg).get_tools()
            combined_tools.extend(server_tools)
            loaded_server_keys.update(server_names)
            logger.info(
                "Loaded %d tool(s) from MCP server(s): %s",
                len(server_tools),
                server_names,
            )

    if tool_names:
        tool_names_set = set(tool_names)
        resolved_servers, unmapped = resolve_servers_for_tool_names(tool_names, mcp_config_raw)

        if unmapped:
            logger.warning(
                "MCP tool(s) not listed in mcp_config.json tools registry: %s",
                sorted(unmapped),
            )

        # Servers already loaded via server_names — only fetch the rest
        servers_to_load = resolved_servers - loaded_server_keys
        if servers_to_load:
            server_cfg = {name: mcp_config[name] for name in servers_to_load if name in mcp_config}
            if server_cfg:
                fetched = await MultiServerMCPClient(server_cfg).get_tools()
                combined_tools.extend(fetched)
                loaded_server_keys.update(servers_to_load)
                logger.info(
                    "Loaded MCP tool(s) %s from server(s): %s",
                    tool_names,
                    sorted(servers_to_load),
                )

        filtered = [
            tool
            for tool in combined_tools
            if normalize_mcp_tool_name(tool) in tool_names_set
        ]
        found = {normalize_mcp_tool_name(t) for t in filtered}
        missing = tool_names_set - found
        if missing:
            logger.warning("Requested MCP tools were not found after load: %s", sorted(missing))
        logger.info(
            "Filtered to %d/%d requested MCP tool(s): %s",
            len(filtered),
            len(combined_tools),
            sorted(found),
        )
        return _dedupe_tools_by_name(filtered), loaded_server_keys

    return _dedupe_tools_by_name(combined_tools), loaded_server_keys
