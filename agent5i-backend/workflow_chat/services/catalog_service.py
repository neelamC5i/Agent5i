"""
Catalog service - Fetches available agent tools, MCP tools, toolkit tools, and agents
using the same logic as the existing APIs (api/tools/, api/agents/).

Used by workflow-chat to build dynamic prompts and validate tool/agent names.
"""

import importlib
import logging
from typing import Any, Dict, List, Optional

from django.core.cache import cache
from django.db import models

logger = logging.getLogger(__name__)

_CATALOG_CACHE_TTL = 60  # seconds


def _normalize_input_params(raw: Any) -> List[Dict[str, Any]]:
    """
    Pass DB input_params through with minimal normalisation.
    Preserves all DB fields (including 'values' for dropdowns) and ensures
    'name' and 'input' are always present.
    """
    if not isinstance(raw, list):
        return []
    result = []
    for p in raw:
        if not isinstance(p, dict):
            continue
        name = p.get("name") or p.get("key") or "input"
        normalized = {**p, "name": name}
        normalized.setdefault("input", "")
        result.append(normalized)
    return result


def get_agent_tools(user) -> List[Dict[str, Any]]:
    """
    Agent tools available to the user (same filter as GET api/tools/agent_tools).
    Returns list of {"id", "name", "input_params"}.
    AgentTool model does not store input_params; list is empty unless extended.
    """
    try:
        from tools.models import AgentTool
        user_id = getattr(user, "id", None)
        if user_id is None:
            qs = AgentTool.objects.filter(is_deleted=False)
        else:
            qs = AgentTool.objects.filter(is_deleted=False).filter(
                models.Q(created_by__contains=0) | models.Q(created_by__contains=user_id)
            )
        return [
            {
                "id": t.id,
                "name": t.name,
                "input_params": _normalize_input_params(getattr(t, "input_params", None) or []),
            }
            for t in qs
        ]
    except Exception as e:
        logger.warning("Failed to load agent tools catalog: %s", e)
        return []


def get_mcp_tools(user) -> List[Dict[str, Any]]:
    """
    MCP tools available to the user (same filter as GET api/tools/mcp_tools).
    Returns list of {"id", "name", "description", "input_params"}.
    """
    try:
        from tools.models import MCPTool
        user_id = getattr(user, "id", None)
        if user_id is None:
            qs = MCPTool.objects.filter(is_deleted=False)
        else:
            qs = MCPTool.objects.filter(is_deleted=False).filter(
                models.Q(created_by__contains=0) | models.Q(created_by__contains=user_id)
            )
        return [
            {
                "id": t.id,
                "name": t.name,
                "description": (t.description or "")[:500],
                "input_params": _normalize_input_params(t.input_params),
            }
            for t in qs
        ]
    except Exception as e:
        logger.warning("Failed to load MCP tools catalog: %s", e)
        return []


def get_toolkit_tools(user=None) -> List[Dict[str, Any]]:
    """
    Toolkit tools (same filter as GET api/tools/tools).
    Returns list of {"id", "name", "description", "input_params"}.
    When DB input_params are empty, derives params from the hub tool's args_schema
    (e.g. DownloadFromAzureBlobTool -> blob_name, container_name, account_name, account_key).
    VaultFileTool's ``file_name`` dropdown ``values`` are populated with the user's
    vault files (single Azure listing per call, shared across any vault tools).
    """
    try:
        from tools.models import Tool
        from hub.core.toolkit.toolkit import get_tool_input_params_from_hub
        from user_files.tool_enrichment import (
            VAULT_TOOL_NAMES,
            build_vault_dropdown_values,
            enrich_vault_tool_input_params,
        )

        qs = Tool.objects.filter(
            models.Q(custom_built=False) | models.Q(custom_built=True, status="approved")
        )
        user_id = getattr(user, "id", None)
        vault_dropdown_values: Optional[List[str]] = None
        result = []
        for t in qs:
            input_params = _normalize_input_params(t.input_params)
            if not input_params:
                hub_params = get_tool_input_params_from_hub(t.name)
                if hub_params:
                    input_params = hub_params
            if user_id is not None and t.name in VAULT_TOOL_NAMES:
                if vault_dropdown_values is None:
                    vault_dropdown_values = build_vault_dropdown_values(user_id)
                input_params = enrich_vault_tool_input_params(
                    t.name, input_params, user_id, vault_dropdown_values
                )
            result.append({
                "id": t.id,
                "name": t.name,
                "description": (t.description or "")[:500],
                "status": getattr(t, "status", "approved") or "approved",
                "image_url": getattr(t, "image_url", "") or "",
                "input_params": input_params,
                "output_params": list(getattr(t, "output_params", None) or []),
            })
        return result
    except Exception as e:
        logger.warning("Failed to load toolkit tools catalog: %s", e)
        return []


def get_agents_catalog(user) -> List[Dict[str, Any]]:
    """
    Built-in and custom agents (same structure as GET api/agents).
    Returns list of categories, each with "label", "description", "agents".
    Each agent has "name", "description", "agent_type", etc.
    """
    try:
        from agents.models import (
            Category,
            Agent,
            CustomAgent,
            CustomSupervisorAgent,
            CustomSequentialAgent,
            AllowedAgents,
        )
        from django.contrib.auth.models import Group

        result = []

        # Categories + built-in agents (respect AllowedAgents if user has a group)
        try:
            user_group = user.groups.first() if user else None
            if user_group:
                allowed_categories = AllowedAgents.objects.filter(
                    group=user_group
                ).values_list("category", flat=True)
                if allowed_categories:
                    categories = Category.objects.filter(id__in=allowed_categories)
                else:
                    categories = Category.objects.all()
            else:
                categories = Category.objects.all()
        except Exception:
            categories = Category.objects.all()

        for category in categories:
            agents = []
            for agent in Agent.objects.filter(category=category):
                system_prompt = ""
                try:
                    agent_module = importlib.import_module(
                        f"hub.core.prompt_hub.{agent.name}"
                    )
                    system_prompt = getattr(agent_module, "SYSTEM_PROMPT", "") or ""
                except Exception:
                    pass
                agents.append({
                    "name": agent.name,
                    "description": agent.description or "",
                    "input_params": agent.input_params,
                    "output_params": agent.output_params,
                    "system_prompt": system_prompt or None,
                    "agent_type": "agent",
                })
            result.append({
                "label": category.name,
                "description": category.description or "",
                "agents": agents,
            })

        # Custom agents - combine:
        # 1. All approved agents (like api/agents - CategoryAgentList)
        # 2. User's own agents even if not approved (like api/custom_agents - CustomAgentView)
        try:
            # Get all approved agents
            approved_agents = CustomAgent.objects.filter(status="approved", is_deleted=False)
            # Get user's own agents (even if not approved) - avoid duplicates
            user_agents = []
            if user:
                user_own_agents = CustomAgent.objects.filter(
                    created_by=user, is_deleted=False
                ).exclude(status="approved")  # Exclude approved since we already have them
                user_agents = list(user_own_agents)
            
            # Combine and deduplicate by name
            all_custom_agents = list(approved_agents) + user_agents
            seen_names = set()
            custom_agents_by_category = {}
            for a in all_custom_agents:
                if a.name not in seen_names:
                    seen_names.add(a.name)
                    cat_label = a.category.strip() if a.category else ""
                    if not cat_label:
                        cat_label = "Custom Agents"
                    custom_agents_by_category.setdefault(cat_label, []).append({
                        "name": a.name,
                        "description": a.description or "",
                        "agent_type": "custom-agent",
                    })
            
            for cat_label, agents in custom_agents_by_category.items():
                result.append({"label": cat_label, "description": "", "agents": agents})
            if not custom_agents_by_category:
                logger.debug("No custom agents found")
        except Exception as e:
            logger.warning("Failed to load custom agents: %s", e, exc_info=True)
            result.append({"label": "Custom Agents", "description": "", "agents": []})

        # Custom supervisor agents - same logic: approved + user's own
        try:
            approved_supervisor = CustomSupervisorAgent.objects.filter(status="approved", is_deleted=False)
            user_supervisor = []
            if user:
                user_own_supervisor = CustomSupervisorAgent.objects.filter(
                    created_by=user, is_deleted=False
                ).exclude(status="approved")
                user_supervisor = list(user_own_supervisor)
            
            all_supervisor = list(approved_supervisor) + user_supervisor
            seen_names = set()
            custom_supervisor = []
            for a in all_supervisor:
                if a.name not in seen_names:
                    seen_names.add(a.name)
                    custom_supervisor.append({
                        "name": a.name,
                        "description": a.description or "",
                        "agent_type": "custom-supervisor",
                    })
            
            result.append({"label": "Custom Supervisor Agents", "description": "", "agents": custom_supervisor})
            if not custom_supervisor:
                logger.debug("No custom supervisor agents found (empty category added)")
        except Exception as e:
            logger.warning("Failed to load custom supervisor agents: %s", e, exc_info=True)
            result.append({"label": "Custom Supervisor Agents", "description": "", "agents": []})

        # Custom sequential agents - same logic: approved + user's own
        try:
            approved_sequential = CustomSequentialAgent.objects.filter(status="approved", is_deleted=False)
            user_sequential = []
            if user:
                user_own_sequential = CustomSequentialAgent.objects.filter(
                    created_by=user, is_deleted=False
                ).exclude(status="approved")
                user_sequential = list(user_own_sequential)
            
            all_sequential = list(approved_sequential) + user_sequential
            seen_names = set()
            custom_sequential = []
            for a in all_sequential:
                if a.name not in seen_names:
                    seen_names.add(a.name)
                    custom_sequential.append({
                        "name": a.name,
                        "description": a.description or "",
                        "agent_type": "custom-sequential",
                    })
            
            result.append({"label": "Custom Sequential Agents", "description": "", "agents": custom_sequential})
            if not custom_sequential:
                logger.debug("No custom sequential agents found (empty category added)")
        except Exception as e:
            logger.warning("Failed to load custom sequential agents: %s", e, exc_info=True)
            result.append({"label": "Custom Sequential Agents", "description": "", "agents": []})

        return result
    except Exception as e:
        logger.warning("Failed to load agents catalog: %s", e)
        return []


def get_workflow_catalog(user=None) -> Dict[str, Any]:
    """
    Single entry point: returns all catalogs needed for workflow-chat.
    Results are cached per-user for _CATALOG_CACHE_TTL seconds to avoid
    redundant DB queries on every request.
    """
    user_id = getattr(user, "id", "anon")
    cache_key = f"wf_catalog_{user_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    result = {
        "agent_tools": get_agent_tools(user),
        "mcp_tools": get_mcp_tools(user),
        "toolkit_tools": get_toolkit_tools(user),
        "agents": get_agents_catalog(user),
    }
    cache.set(cache_key, result, _CATALOG_CACHE_TTL)
    return result
