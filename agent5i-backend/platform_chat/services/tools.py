"""
Platform chat tools — async LangChain tools covering all Agent5i platform operations.

User context is injected via ContextVar (_current_user) set by the agent service before
each streaming call. Tools read the user directly without needing it passed as an argument,
keeping tool signatures clean for LLM function calling.
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
import tempfile
import uuid
from contextvars import ContextVar
from functools import wraps
from typing import Optional

from asgiref.sync import sync_to_async
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

# ─── User context ────────────────────────────────────────────────────────────

_current_user: ContextVar = ContextVar("platform_chat_user", default=None)


def _user():
    u = _current_user.get()
    if u is None:
        raise RuntimeError("No user in context — bind_user() must be called before tools run.")
    return u


def bind_user(user):
    """Set the request user into the ContextVar. Returns the token for reset."""
    return _current_user.set(user)


# ─── Helper: structured action result ─────────────────────────────────────────

def _action(action_type: str, data: dict, message: str) -> str:
    """Return a JSON string that encodes both the human message and structured data."""
    return json.dumps({
        "message": message,
        "action_type": action_type,
        "data": data,
    })


def _split_and_validate_agent_tools(user, tools: Optional[list]):
    """Split requested tool names into (agent_tools, mcp_tools, invalid) using the catalog.

    MCP tools live in separate CustomAgent fields (mcp_tools / use_mcp_tools);
    storing them under 'tools' makes the agent fail at runtime.
    """
    from workflow_chat.services.catalog_service import get_workflow_catalog

    catalog = get_workflow_catalog(user)
    agent_tool_names = {t["name"] for t in catalog.get("agent_tools", []) if t.get("name")}
    mcp_names = {t["name"] for t in catalog.get("mcp_tools", []) if t.get("name")}

    valid_tools, valid_mcp, invalid = [], [], []
    for name in tools or []:
        if name in agent_tool_names:
            valid_tools.append(name)
        elif name in mcp_names:
            valid_mcp.append(name)
        else:
            invalid.append(name)
    return valid_tools, valid_mcp, invalid, sorted(agent_tool_names | mcp_names)


def _validate_skills(skills: Optional[list]):
    """Return (valid_skills, invalid_skills) against hub/core/skills directories."""
    if not skills:
        return [], []
    try:
        from django.conf import settings
        skills_dir = os.path.join(settings.BASE_DIR, "hub", "core", "skills")
        available = {
            d for d in os.listdir(skills_dir)
            if os.path.isdir(os.path.join(skills_dir, d))
        }
    except Exception:
        return list(skills), []
    valid = [s for s in skills if s in available]
    invalid = [s for s in skills if s not in available]
    return valid, invalid


def _persist_workflow(user, wf: dict) -> dict:
    """Apply vault enrichment before saving orchestration JSON."""
    from user_files.tool_enrichment import apply_vault_tool_enrichment_to_workflow

    enriched = dict(wf)
    apply_vault_tool_enrichment_to_workflow(enriched, user.id)
    return enriched


def _workflow_fingerprint(wf: Optional[dict]):
    """Structural fingerprint of a workflow, ignoring cosmetic fields.

    Position, dragging, selected, measured, etc. always differ between the
    editor canvas and the saved JSON; comparing them produces false
    "unsaved changes" errors. Only execution-relevant fields matter here.
    """
    if not wf:
        return None
    nodes = []
    for n in sorted(wf.get("nodes", []), key=lambda x: str(x.get("id"))):
        d = n.get("data") or {}
        nodes.append((
            d.get("name"),
            d.get("type"),
            d.get("step"),
            d.get("system_prompt") or "",
            tuple(d.get("tools") or []),
            tuple(sorted(
                (str(p.get("name")), str(p.get("input", "")))
                for p in (d.get("input_params") or [])
                if isinstance(p, dict)
            )),
        ))
    edges = tuple(sorted(
        (str(e.get("source")), str(e.get("target")))
        for e in wf.get("edges", [])
    ))
    return (tuple(nodes), edges)


def _cron_to_rrule(cron_expression: str) -> str:
    """Convert a standard 5-field cron string to an RRULE for Prefect."""
    parts = cron_expression.strip().split()
    if len(parts) != 5:
        raise ValueError(
            f"Expected 5-field cron (minute hour day month weekday), got: {cron_expression!r}"
        )

    minute, hour, dom, month, dow = parts
    if dom != "*" or month != "*":
        raise ValueError(
            "Only daily or weekly cron schedules are supported (use * for day-of-month and month)."
        )

    try:
        hour_i = int(hour)
        minute_i = int(minute)
    except ValueError as exc:
        raise ValueError(f"Hour and minute must be integers in: {cron_expression!r}") from exc

    if not (0 <= hour_i <= 23 and 0 <= minute_i <= 59):
        raise ValueError("Hour must be 0-23 and minute 0-59.")

    if dow == "*":
        return f"FREQ=DAILY;BYHOUR={hour_i};BYMINUTE={minute_i}"

    dow_map = {
        "0": "SU", "7": "SU", "sun": "SU", "sunday": "SU",
        "1": "MO", "mon": "MO", "monday": "MO",
        "2": "TU", "tue": "TU", "tuesday": "TU",
        "3": "WE", "wed": "WE", "wednesday": "WE",
        "4": "TH", "thu": "TH", "thursday": "TH",
        "5": "FR", "fri": "FR", "friday": "FR",
        "6": "SA", "sat": "SA", "saturday": "SA",
    }
    bydays: list[str] = []
    for segment in dow.split(","):
        segment = segment.strip().lower()
        if not segment:
            continue
        if "-" in segment:
            start, end = segment.split("-", 1)
            start_key, end_key = start.strip(), end.strip()
            if start_key not in dow_map or end_key not in dow_map:
                raise ValueError(f"Unsupported day range in cron: {segment!r}")
            order = ["SU", "MO", "TU", "WE", "TH", "FR", "SA"]
            start_idx = order.index(dow_map[start_key])
            end_idx = order.index(dow_map[end_key])
            if start_idx <= end_idx:
                bydays.extend(order[start_idx : end_idx + 1])
            else:
                bydays.extend(order[start_idx:] + order[: end_idx + 1])
        elif segment in dow_map:
            bydays.append(dow_map[segment])
        else:
            raise ValueError(f"Unsupported weekday in cron: {segment!r}")

    byday_str = ",".join(dict.fromkeys(bydays))
    return f"FREQ=WEEKLY;BYDAY={byday_str};BYHOUR={hour_i};BYMINUTE={minute_i}"


_BLOCKING_THREAD_TOOLS = frozenset({"execute_python", "run_orchestration", "execute_agent"})


def platform_tool(func):
    """Expose a sync tool implementation as an async LangChain tool."""
    @wraps(func)
    async def async_impl(*args, **kwargs):
        if func.__name__ in _BLOCKING_THREAD_TOOLS:
            return await asyncio.to_thread(func, *args, **kwargs)
        return await sync_to_async(func, thread_sensitive=True)(*args, **kwargs)

    return tool(async_impl)


# ═══════════════════════════════════════════════════════════════════════════════
# AGENT TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@platform_tool
def list_agents(category: Optional[str] = None) -> str:
    """List all available agents on the platform (built-in and custom agents).
    Optionally filter by category name.
    """
    try:
        from workflow_chat.services.catalog_service import get_agents_catalog
        user = _user()
        agents_by_category = get_agents_catalog(user)
        if category:
            agents_by_category = [
                c for c in agents_by_category
                if category.lower() in c.get("label", "").lower()
            ]
        result = []
        for cat in agents_by_category:
            for a in cat.get("agents", []):
                result.append({
                    "name": a.get("name"),
                    "description": a.get("description", ""),
                    "category": cat.get("label", ""),
                    "type": a.get("agent_type", a.get("type", "agent")),
                })
        return json.dumps({"agents": result, "total": len(result)})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def get_agent_details(agent_name: str) -> str:
    """Get full details of a specific agent by name (built-in or custom)."""
    try:
        from agents.models import CustomAgent
        user = _user()

        custom = CustomAgent.objects.filter(
            name__iexact=agent_name, created_by=user, is_deleted=False
        ).first()
        if custom:
            return json.dumps({
                "id": custom.id,
                "name": custom.name,
                "description": custom.description,
                "system_prompt": custom.system_prompt,
                "tools": custom.tools,
                "skills": custom.skills,
                "status": custom.status,
                "type": "custom",
            })

        from agents.models import Agent
        builtin = Agent.objects.filter(name__iexact=agent_name).first()
        if builtin:
            return json.dumps({
                "id": builtin.id,
                "name": builtin.name,
                "description": builtin.description,
                "type": "built-in",
            })

        return json.dumps({"error": f"Agent '{agent_name}' not found."})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def create_custom_agent(
    name: str,
    system_prompt: str,
    description: str = "",
    tools: Optional[list] = None,
    skills: Optional[list] = None,
    category: str = "",
) -> str:
    """Create a new custom agent on the platform.

    Args:
        name: Unique name for the agent.
        system_prompt: The system prompt that defines the agent's behaviour.
        description: Short description of what the agent does.
        tools: List of tool names to give the agent (e.g. ["WebsiteCrawlerTool"]).
            Use exact names from the AVAILABLE AGENT TOOLS / MCP TOOLS lists.
        skills: List of skill names (optional).
        category: Category label for grouping.
    """
    try:
        from agents.models import CustomAgent
        user = _user()

        valid_tools, valid_mcp, invalid, allowed = _split_and_validate_agent_tools(user, tools)
        if invalid:
            return json.dumps({
                "error": f"Unknown agent tool name(s): {', '.join(invalid)}.",
                "hint": "Use exact names from the AVAILABLE AGENT TOOLS or MCP TOOLS lists "
                        "(or call list_available_tools).",
                "available_sample": allowed[:10],
            })
        valid_skills, invalid_skills = _validate_skills(skills)
        if invalid_skills:
            return json.dumps({
                "error": f"Unknown skill name(s): {', '.join(invalid_skills)}.",
                "hint": "Valid skills are the directories under hub skills "
                        "(e.g. data_analysis, write_sql, web_research).",
            })

        agent = CustomAgent.objects.create(
            name=name,
            system_prompt=system_prompt,
            description=description,
            tools=valid_tools,
            use_mcp_tools=bool(valid_mcp),
            mcp_tools=valid_mcp,
            skills=valid_skills,
            category=category,
            created_by=user,
            status="inactive",
        )
        data = {
            "id": agent.id,
            "name": agent.name,
            "description": agent.description,
            "status": agent.status,
        }
        return _action("agent_created", data, f"Created agent '{name}' successfully (ID: {agent.id}).")
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def edit_custom_agent(
    agent_name: str,
    system_prompt: Optional[str] = None,
    description: Optional[str] = None,
    tools: Optional[list] = None,
    skills: Optional[list] = None,
    new_name: Optional[str] = None,
) -> str:
    """Edit an existing custom agent. Only provide the fields you want to change."""
    try:
        from agents.models import CustomAgent
        user = _user()
        agent = CustomAgent.objects.filter(
            name__iexact=agent_name, created_by=user, is_deleted=False
        ).first()
        if not agent:
            return json.dumps({"error": f"Custom agent '{agent_name}' not found."})

        if system_prompt is not None:
            agent.system_prompt = system_prompt
        if description is not None:
            agent.description = description
        if tools is not None:
            valid_tools, valid_mcp, invalid, allowed = _split_and_validate_agent_tools(user, tools)
            if invalid:
                return json.dumps({
                    "error": f"Unknown agent tool name(s): {', '.join(invalid)}.",
                    "hint": "Use exact names from the AVAILABLE AGENT TOOLS or MCP TOOLS "
                            "lists (or call list_available_tools).",
                    "available_sample": allowed[:10],
                })
            agent.tools = valid_tools
            agent.mcp_tools = valid_mcp
            agent.use_mcp_tools = bool(valid_mcp)
        if skills is not None:
            valid_skills, invalid_skills = _validate_skills(skills)
            if invalid_skills:
                return json.dumps({
                    "error": f"Unknown skill name(s): {', '.join(invalid_skills)}.",
                })
            agent.skills = valid_skills
        if new_name:
            agent.name = new_name
        agent.save()

        data = {"id": agent.id, "name": agent.name, "status": agent.status}
        return _action("agent_edited", data, f"Updated agent '{agent.name}' successfully.")
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def publish_custom_agent(agent_name: str) -> str:
    """Publish (submit for approval) a custom agent so it becomes available platform-wide."""
    try:
        from agents.models import CustomAgent
        user = _user()
        agent = CustomAgent.objects.filter(
            name__iexact=agent_name, created_by=user, is_deleted=False
        ).first()
        if not agent:
            return json.dumps({"error": f"Custom agent '{agent_name}' not found."})
        agent.status = "pending"
        agent.save()
        data = {"id": agent.id, "name": agent.name, "status": agent.status}
        return _action("agent_edited", data, f"Agent '{agent.name}' submitted for approval (status: pending).")
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def delete_custom_agent(agent_name: str) -> str:
    """Delete a custom agent you own. This is a soft delete (recoverable by admin)."""
    try:
        from agents.models import CustomAgent
        user = _user()
        agent = CustomAgent.objects.filter(
            name__iexact=agent_name, created_by=user, is_deleted=False
        ).first()
        if not agent:
            return json.dumps({"error": f"Custom agent '{agent_name}' not found."})
        agent.is_deleted = True
        agent.save()
        return json.dumps({"message": f"Agent '{agent_name}' deleted successfully."})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def execute_agent(agent_name: str, user_input: str, model: str = "gpt-5.4-mini") -> str:
    """Execute an agent with a given input and return the result.

    Args:
        agent_name: Name of the agent to run.
        user_input: The input to send to the agent.
        model: LLM model to use (default: gpt-5.4-mini).
    """
    try:
        from agents.services import execute_agent as _exec
        from agents.models import CustomAgent

        user = _user()

        # Build metadata based on whether it's a custom or built-in agent
        custom = CustomAgent.objects.filter(
            name__iexact=agent_name, created_by=user, is_deleted=False
        ).first()

        if custom:
            import json as _json
            metadata = {
                "mode": "single",
                "user_id": user.id,
                "username": user.username,
                "agent_type": "custom-agent",
                "agent_name": agent_name,
                "model": {"input": model, "name": "model"},
                "system_prompt": custom.system_prompt,
                "tools": custom.tools,
                "skills": custom.skills or [],
                "rules": [],
                "outputType": [],
                "input_variables": [],
                "use_mcp_tools": custom.use_mcp_tools,
                "mcp_tools": custom.mcp_tools or [],
                "chat_history": [],
            }
            result = _exec("SkeletonGraphAgent", user_input, metadata)
        else:
            metadata = {
                "mode": "single",
                "user_id": user.id,
                "username": user.username,
                "chat_history": [],
            }
            result = _exec(agent_name, user_input, metadata)

        msg = result.get("message", "") if isinstance(result, dict) else str(result)
        data = {
            "agent_name": agent_name,
            "result": msg[:2000],
            "metainfo": result.get("metainfo", {}) if isinstance(result, dict) else {},
        }
        return _action("execution_result", data, f"Agent '{agent_name}' result:\n\n{msg[:2000]}")
    except Exception as exc:
        logger.exception("execute_agent tool failed")
        return json.dumps({"error": str(exc)})


# ═══════════════════════════════════════════════════════════════════════════════
# ORCHESTRATION TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@platform_tool
def list_orchestrations() -> str:
    """List all orchestrations (recipes/workflows) owned by the current user."""
    try:
        from recipes.models import Recipe
        user = _user()
        recipes = Recipe.objects.filter(author=user, is_deleted=False).order_by("-modified_on")
        result = [
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "environment": r.environment,
                "node_count": len(r.workflow.get("nodes", [])) if isinstance(r.workflow, dict) else 0,
                "modified_on": r.modified_on.isoformat() if r.modified_on else None,
            }
            for r in recipes
        ]
        return json.dumps({"orchestrations": result, "total": len(result)})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def get_orchestration_details(recipe_id: int) -> str:
    """Get full details of an orchestration including its workflow JSON and last run status."""
    try:
        from recipes.models import Recipe, ExecutionHistory
        user = _user()
        try:
            recipe = Recipe.objects.get(id=recipe_id, author=user, is_deleted=False)
        except Recipe.DoesNotExist:
            return json.dumps({"error": f"Orchestration {recipe_id} not found."})

        last_run = ExecutionHistory.objects.filter(recipe=recipe).order_by("-executed_at").first()
        return json.dumps({
            "id": recipe.id,
            "name": recipe.name,
            "description": recipe.description,
            "environment": recipe.environment,
            "workflow": recipe.workflow,
            "last_run": {
                "status": last_run.status,
                "executed_at": last_run.executed_at.isoformat(),
            } if last_run else None,
        })
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def create_orchestration(name: str, description: str = "", workflow: Optional[dict] = None) -> str:
    """Create a new orchestration (workflow/recipe).

    Before calling this, use canvas tools (add_agent_node, add_tool_node, connect_nodes, etc.)
    to build the workflow on the in-memory canvas. If workflow is omitted, the current canvas
    state is saved (same session as platform chat).

    Args:
        name: Name for the orchestration.
        description: Optional description.
        workflow: Optional workflow JSON override. Defaults to the current canvas workflow.
    """
    try:
        from recipes.models import Recipe
        from workflow_chat.services.workflow_service import WorkflowService
        from workflow_chat.tools.workflow_tools import get_current_workflow, set_current_workflow
        from platform_chat.context import normalize_workflow

        user = _user()
        wf = normalize_workflow(workflow) if workflow else normalize_workflow(get_current_workflow())
        if not wf:
            wf = WorkflowService.get_empty_workflow()

        from workflow_chat.services.catalog_service import get_workflow_catalog

        validation = WorkflowService.validate_workflow(wf)
        if not validation["valid"]:
            return json.dumps({
                "error": "Invalid workflow",
                "details": validation["errors"],
                "hint": "Use add_agent_node / add_tool_node / connect_nodes on the canvas first.",
            })

        catalog = get_workflow_catalog(user)
        name_validation = WorkflowService.validate_workflow_catalog_names(wf, catalog)
        if not name_validation["valid"]:
            return json.dumps({
                "error": "Invalid tool or agent names in workflow",
                "details": name_validation["errors"],
                "hint": "Use exact names from list_available_tools / list_agents or the AVAILABLE sections in chat.",
            })

        node_count = len(wf.get("nodes", []))
        wf = _persist_workflow(user, wf)
        try:
            recipe = Recipe.objects.create(
                name=name,
                description=description,
                workflow=wf,
                author=user,
                environment="inactive",
            )
        except Exception as exc:
            from django.db import IntegrityError
            if isinstance(exc, IntegrityError):
                return json.dumps({
                    "error": f"An orchestration named '{name}' already exists.",
                    "hint": "Choose a different name or call edit_orchestration on the existing one.",
                })
            raise
        set_current_workflow(wf)
        from workflow_chat.tools.workflow_tools import set_canvas_meta
        set_canvas_meta("recipe_id", recipe.id)
        data = {
            "id": recipe.id,
            "name": recipe.name,
            "description": recipe.description,
            "node_count": node_count,
            "workflow": wf,
        }
        if node_count == 0:
            msg = (
                f"Created orchestration '{name}' (ID: {recipe.id}) with no steps yet. "
                "Use add_agent_node or add_tool_node on the canvas, then call edit_orchestration "
                f"with recipe_id={recipe.id} to save nodes before opening the editor."
            )
        else:
            msg = (
                f"Created orchestration '{name}' (ID: {recipe.id}) with {node_count} node(s). "
                "The user can open it in the editor."
            )
        return _action("orchestration_created", data, msg)
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def edit_orchestration(recipe_id: int, workflow: Optional[dict] = None) -> str:
    """Save the workflow of an existing orchestration.

    Defaults to the current session canvas when workflow is omitted (same as create_orchestration).
    Call this after using canvas tools (add_agent_node, connect_nodes, etc.) to persist changes.
    """
    try:
        from recipes.models import Recipe
        from workflow_chat.services.catalog_service import get_workflow_catalog
        from workflow_chat.services.workflow_service import WorkflowService
        from workflow_chat.tools.workflow_tools import get_current_workflow, set_current_workflow
        from platform_chat.context import normalize_workflow

        user = _user()
        try:
            recipe = Recipe.objects.get(id=recipe_id, author=user, is_deleted=False)
        except Recipe.DoesNotExist:
            return json.dumps({"error": f"Orchestration {recipe_id} not found."})

        wf = normalize_workflow(workflow) if workflow else normalize_workflow(get_current_workflow())
        if not wf:
            return json.dumps({
                "error": "No workflow to save.",
                "hint": "Use canvas tools first or pass workflow JSON explicitly.",
            })

        validation = WorkflowService.validate_workflow(wf)
        if not validation["valid"]:
            return json.dumps({
                "error": "Invalid workflow",
                "details": validation["errors"],
                "hint": "Use add_agent_node / add_tool_node / connect_nodes on the canvas first.",
            })

        catalog = get_workflow_catalog(user)
        # Names already in the saved recipe are grandfathered so legacy
        # orchestrations stay editable even if a tool/agent was retired.
        name_validation = WorkflowService.validate_workflow_catalog_names(
            wf, catalog, known_workflow=normalize_workflow(recipe.workflow)
        )
        if not name_validation["valid"]:
            return json.dumps({
                "error": "Invalid tool or agent names in workflow",
                "details": name_validation["errors"],
                "hint": "Use exact names from list_available_tools / list_agents.",
            })

        wf = _persist_workflow(user, wf)
        recipe.workflow = wf
        recipe.save()
        set_current_workflow(wf)
        from workflow_chat.tools.workflow_tools import set_canvas_meta
        set_canvas_meta("recipe_id", recipe.id)
        node_count = len(wf.get("nodes", []))
        data = {
            "id": recipe.id,
            "name": recipe.name,
            "node_count": node_count,
            "workflow": wf,
        }
        return _action(
            "orchestration_edited",
            data,
            f"Updated orchestration '{recipe.name}' workflow ({node_count} node(s)).",
        )
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def delete_orchestration(recipe_id: int) -> str:
    """Soft-delete an orchestration you own."""
    try:
        from recipes.models import Recipe
        user = _user()
        try:
            recipe = Recipe.objects.get(id=recipe_id, author=user, is_deleted=False)
        except Recipe.DoesNotExist:
            return json.dumps({"error": f"Orchestration {recipe_id} not found."})
        recipe.is_deleted = True
        recipe.save()
        return json.dumps({"message": f"Orchestration '{recipe.name}' deleted."})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def schedule_orchestration(
    recipe_id: int,
    cron_expression: str,
    timezone: str = "UTC",
) -> str:
    """Schedule an orchestration to run on a recurring cron schedule.

    Args:
        recipe_id: ID of the orchestration to schedule.
        cron_expression: Standard cron string, e.g. "0 9 * * 1-5" for weekdays at 9am.
        timezone: Timezone name, e.g. "Asia/Kolkata", "America/New_York". Defaults to UTC.
    """
    try:
        from recipes.models import Recipe
        from recipes.prefect_service import Engine
        from config.settings import CURRENT_DB
        user = _user()
        try:
            recipe = Recipe.objects.get(id=recipe_id, author=user, is_deleted=False)
        except Recipe.DoesNotExist:
            return json.dumps({"error": f"Orchestration {recipe_id} not found."})

        session_id = str(uuid.uuid4())
        try:
            rrule = _cron_to_rrule(cron_expression)
        except ValueError as exc:
            return json.dumps({
                "error": str(exc),
                "hint": 'Use a 5-field cron like "0 9 * * 1-5" for weekdays at 9:00.',
            })

        Engine(
            data=recipe.workflow,
            recipe=recipe,
            user=user,
            schedule=True,
            trigger=rrule,
            db_used=CURRENT_DB,
            session_id=session_id,
        )
        data = {
            "id": recipe.id,
            "name": recipe.name,
            "cron": cron_expression,
            "timezone": timezone,
        }
        return _action(
            "schedule_created",
            data,
            f"Scheduled '{recipe.name}' with cron '{cron_expression}' ({timezone}).",
        )
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@tool
async def remove_schedule(recipe_id: int) -> str:
    """Remove the recurring schedule from an orchestration."""
    try:
        from recipes.models import Recipe
        from prefect import get_client
        from prefect.client.schemas.filters import DeploymentFilter

        user = await sync_to_async(_user, thread_sensitive=True)()

        @sync_to_async
        def _get_recipe():
            return Recipe.objects.get(id=recipe_id, author=user, is_deleted=False)

        try:
            recipe = await _get_recipe()
        except Recipe.DoesNotExist:
            return json.dumps({"error": f"Orchestration {recipe_id} not found."})

        async with get_client() as client:
            deployments = await client.read_deployments(
                deployment_filter=DeploymentFilter(name={"any_": [recipe.name]}),
                limit=1,
            )
            if deployments:
                await client.delete_deployment(deployment_id=deployments[0].id)
                return json.dumps({"message": f"Schedule for '{recipe.name}' removed."})
        return json.dumps({"message": f"No active schedule found for '{recipe.name}'."})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def run_orchestration(recipe_id: int) -> str:
    """Execute an orchestration immediately and return the result.

    Runs the workflow saved in the database. If the session canvas has unsaved changes
    for this orchestration, call edit_orchestration(recipe_id) first.
    """
    try:
        from recipes.models import Recipe
        from recipes.services import WorkflowEngine
        from workflow_chat.tools.workflow_tools import get_canvas_meta, get_current_workflow
        from platform_chat.context import normalize_workflow

        user = _user()
        try:
            recipe = Recipe.objects.get(id=recipe_id, author=user, is_deleted=False)
        except Recipe.DoesNotExist:
            return json.dumps({"error": f"Orchestration {recipe_id} not found."})

        canvas_wf = normalize_workflow(get_current_workflow())
        saved_wf = normalize_workflow(recipe.workflow)
        if (
            canvas_wf
            and canvas_wf.get("nodes")
            and get_canvas_meta("recipe_id") == recipe_id
            and _workflow_fingerprint(canvas_wf) != _workflow_fingerprint(saved_wf)
        ):
            return json.dumps({
                "error": "Unsaved canvas changes detected.",
                "hint": f"Call edit_orchestration(recipe_id={recipe_id}) to save the canvas before running.",
                "canvas_nodes": len(canvas_wf.get("nodes", [])),
                "saved_nodes": len(saved_wf.get("nodes", [])) if saved_wf else 0,
            })

        session_id = str(uuid.uuid4())
        result = WorkflowEngine().execute_workflow(
            recipe.workflow, recipe=recipe, user=user, session_id=session_id
        )
        data = {
            "id": recipe.id,
            "name": recipe.name,
            "result_summary": str(result.get("result", ""))[:500] if isinstance(result, dict) else str(result)[:500],
        }
        return _action("execution_result", data, f"Orchestration '{recipe.name}' executed. Result:\n\n{data['result_summary']}")
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def get_execution_history(recipe_id: int, limit: int = 5) -> str:
    """Get the execution history for an orchestration (last N runs)."""
    try:
        from recipes.models import Recipe, ExecutionHistory
        user = _user()
        try:
            recipe = Recipe.objects.get(id=recipe_id, author=user, is_deleted=False)
        except Recipe.DoesNotExist:
            return json.dumps({"error": f"Orchestration {recipe_id} not found."})

        runs = ExecutionHistory.objects.filter(recipe=recipe).order_by("-executed_at")[:limit]
        history = [
            {
                "id": r.id,
                "status": r.status,
                "executed_at": r.executed_at.isoformat(),
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                "tokens_used": r.tokens_used,
                "error": r.error[:200] if r.error else None,
            }
            for r in runs
        ]
        return json.dumps({
            "orchestration": recipe.name,
            "history": history,
            "total_shown": len(history),
        })
    except Exception as exc:
        return json.dumps({"error": str(exc)})


# ═══════════════════════════════════════════════════════════════════════════════
# UTILITY TOOLS
# ═══════════════════════════════════════════════════════════════════════════════

@platform_tool
def generate_curl_command(agent_name: str) -> str:
    """Generate a curl command to call an agent via the REST API from external applications.

    This returns a ready-to-use curl command with placeholder values for the
    authentication token and base URL.

    Args:
        agent_name: Name of the agent to generate the curl for.
    """
    try:
        from agents.models import CustomAgent
        user = _user()

        custom = CustomAgent.objects.filter(
            name__iexact=agent_name, created_by=user, is_deleted=False
        ).first()
        agent_type = "custom-agent" if custom else "agent"

        curl = f"""curl -X POST "${{API_BASE_URL}}/api/agents/execute/stream" \\
  -H "Authorization: Bearer ${{ACCESS_TOKEN}}" \\
  -F "name={agent_name}" \\
  -F "agent_type={agent_type}" \\
  -F "user_input=Your input here" \\
  -F "rules=[]" \\
  -F "outputType=[]" \\
  -F "input_variables=[]"

# Notes:
# - API_BASE_URL: your Agent5i backend URL (e.g. https://api.agent5i.com)
# - ACCESS_TOKEN: JWT token from POST /api/administration/login
# - Response: Server-Sent Events stream (text/event-stream)
#   data: {{"type": "chunk", "content": "..."}}
#   data: {{"type": "done", "session_id": "...", "message": "...", "metainfo": {{...}}}}
"""
        data = {"agent_name": agent_name, "curl": curl}
        return _action("curl_generated", data, f"Here is the curl command to call **{agent_name}**:\n\n```bash\n{curl}\n```")
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def list_available_tools() -> str:
    """List all available tools on the platform: toolkit tools, agent tools, and MCP tools."""
    try:
        from workflow_chat.services.catalog_service import get_toolkit_tools, get_agent_tools, get_mcp_tools
        user = _user()
        toolkit = get_toolkit_tools(user)
        agent_tools = get_agent_tools(user)
        mcp = get_mcp_tools(user)
        return json.dumps({
            "toolkit_tools": [{"name": t["name"], "description": t.get("description", "")[:100]} for t in toolkit],
            "agent_tools": [{"name": t["name"]} for t in agent_tools],
            "mcp_tools": [{"name": t["name"], "description": t.get("description", "")[:100]} for t in mcp],
            "totals": {
                "toolkit": len(toolkit),
                "agent_tools": len(agent_tools),
                "mcp": len(mcp),
            },
        })
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def get_token_usage(limit: int = 20) -> str:
    """Get the current user's token usage statistics (recent executions and totals)."""
    try:
        from administration.models import TokenUsage, UserAccess
        user = _user()
        recent = list(
            TokenUsage.objects.filter(user=user)
            .order_by("-timestamp")[:limit]
            .values("token_count", "cost", "source", "timestamp", "status")
        )
        for row in recent:
            row["timestamp"] = row["timestamp"].isoformat()
            row["cost"] = float(row["cost"]) if row["cost"] else 0.0

        try:
            access = UserAccess.objects.get(user=user)
            quota = {
                "tokens_used": access.tokens_used,
                "max_tokens": access.max_tokens,
                "executions_used": access.executions_used,
                "max_executions": access.max_executions,
            }
        except UserAccess.DoesNotExist:
            quota = None

        return json.dumps({"quota": quota, "recent_usage": recent})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def list_user_files() -> str:
    """List files the current user has uploaded to the vault."""
    try:
        from user_files.azure_storage import list_user_files as _list
        user = _user()
        files = _list(user.id)
        simplified = [
            {
                "name": f.get("name", ""),
                "size": f.get("size", 0),
                "last_modified": str(f.get("last_modified", "")),
            }
            for f in (files or [])
        ]
        return json.dumps({"files": simplified, "total": len(simplified)})
    except Exception as exc:
        return json.dumps({"error": str(exc)})


@platform_tool
def get_user_permissions() -> str:
    """Get the current user's permissions, group memberships, and model access."""
    try:
        from administration.models import UserAccess
        from administration.models import ModelAccessRestriction
        user = _user()

        groups = list(user.groups.values_list("name", flat=True))

        try:
            access = UserAccess.objects.get(user=user)
            quota = {
                "max_tokens": access.max_tokens,
                "tokens_used": access.tokens_used,
                "max_executions": access.max_executions,
                "executions_used": access.executions_used,
            }
        except Exception:
            quota = None

        # Find models the user can access
        try:
            from workflow_chat.views import _get_available_models
            models = [m["id"] for m in _get_available_models(user)]
        except Exception:
            models = []

        return json.dumps({
            "username": user.username,
            "email": user.email,
            "is_staff": user.is_staff,
            "groups": groups,
            "quota": quota,
            "accessible_models": models,
        })
    except Exception as exc:
        return json.dumps({"error": str(exc)})


# ═══════════════════════════════════════════════════════════════════════════════
# PYTHON SANDBOX
# ═══════════════════════════════════════════════════════════════════════════════

@platform_tool
def execute_python(code: str) -> str:
    """Write and execute Python code. Returns the stdout output or error message.

    Use this for data analysis, transformations, calculations, or any computation.
    Available libraries: json, math, re, datetime, collections, itertools, statistics.
    Standard data libraries (pandas, numpy) may be available depending on the environment.
    Execution is time-limited to 30 seconds. Output is capped at 8000 characters.

    Args:
        code: Valid Python code to execute. Use print() to produce output.
    """
    tmpfile = None
    try:
        fd, tmpfile = tempfile.mkstemp(suffix=".py")
        with os.fdopen(fd, "w") as f:
            f.write(code)

        result = subprocess.run(
            [sys.executable, tmpfile],
            capture_output=True,
            text=True,
            timeout=30,
        )
        output = result.stdout
        if result.returncode != 0 and result.stderr:
            output += f"\nError:\n{result.stderr}"
        return output[:8000] if output else "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: execution timed out (30s limit)."
    except Exception as exc:
        return f"Error: {exc}"
    finally:
        if tmpfile and os.path.exists(tmpfile):
            os.unlink(tmpfile)


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL REGISTRY
# ═══════════════════════════════════════════════════════════════════════════════

PLATFORM_TOOLS = [
    # Agents
    list_agents,
    get_agent_details,
    create_custom_agent,
    edit_custom_agent,
    publish_custom_agent,
    delete_custom_agent,
    execute_agent,
    # Orchestrations
    list_orchestrations,
    get_orchestration_details,
    create_orchestration,
    edit_orchestration,
    delete_orchestration,
    schedule_orchestration,
    remove_schedule,
    run_orchestration,
    get_execution_history,
    # Utilities
    generate_curl_command,
    list_available_tools,
    get_token_usage,
    list_user_files,
    get_user_permissions,
    # Code execution
    execute_python,
]


def _workflow_tools(catalog=None):
    from workflow_chat.tools.workflow_tools import (
        AddAgentNodeTool,
        AddToolNodeTool,
        ConnectNodesTool,
        DeleteNodeTool,
        EditNodeTool,
        AddForLoopTool,
        AddFilterConditionTool,
        GetWorkflowStateTool,
        AddStickyNoteTool,
        EditStickyNoteTool,
        DeleteStickyNoteTool,
    )
    return [
        AddAgentNodeTool(catalog=catalog),
        AddToolNodeTool(catalog=catalog),
        ConnectNodesTool(),
        DeleteNodeTool(),
        EditNodeTool(catalog=catalog),
        AddForLoopTool(),
        AddFilterConditionTool(),
        GetWorkflowStateTool(),
        AddStickyNoteTool(),
        EditStickyNoteTool(),
        DeleteStickyNoteTool(),
    ]


def get_tools_for_page(page: str, workflow=None, catalog=None) -> list:
    """Return the full platform toolset, plus canvas tools when a workflow session is active.

    Page awareness is handled in the system prompt (page_context_section), not by
    removing tools — stripping tools per page made the model call tools that did
    not exist (the prompt still described the canvas-first creation flow).
    """
    del page  # focus is steered via the prompt, not tool availability
    tools = list(PLATFORM_TOOLS)
    if workflow is not None:
        try:
            tools.extend(_workflow_tools(catalog))
        except Exception:
            logger.warning("Could not load workflow tools", exc_info=True)
    return tools


def get_all_tools(workflow=None, catalog=None):
    """Backward-compatible alias."""
    return get_tools_for_page("other", workflow=workflow, catalog=catalog)
