"""
Shared page_context normalization and prompt sections for platform chat.
"""

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

VALID_PAGES = frozenset({
    "orchestration_create",
    "orchestration_edit",
    "agent",
    "orchestration_list",
    "home",
    "other",
})

PAGE_CONTEXT_SCHEMA = {
    "page": "orchestration_edit | orchestration_create | agent | orchestration_list | home | other",
    "pathname": "/recipe/inactive/edit/123",
    "recipe_id": 123,
    "recipe_name": "My Flow",
    "agent_id": 45,
    "agent_name": "Research Agent",
    "workflow": {"nodes": [], "edges": [], "stickyNotes": []},
    "selected_node_id": None,
    "selected_step": None,
    "unsaved_changes": False,
}

SYSTEM_PROMPT = """You are the Agent5i platform assistant — a universal interface to the Agent5i AI platform.

You help users accomplish everything the platform offers through natural language, without needing to navigate the UI manually.

## What you can do

**Agents**
- List available agents (built-in and custom)
- Get details about any agent
- Create new custom agents with a system prompt and tools
- Edit, publish, or delete custom agents
- Execute any agent with a given input

**Orchestrations**
- List, create, edit, or delete orchestrations (multi-agent workflows)
- When creating an orchestration from chat (any page), first use canvas tools (add_agent_node, add_tool_node) on the session canvas — nodes auto-connect in step order — then call create_orchestration so it is not empty
- When **orchestration ID (recipe_id)** is in context, use **edit_orchestration(recipe_id)** to save canvas changes — never create_orchestration for an existing orchestration
- **edit_orchestration** reads the session canvas automatically when workflow is omitted — call it after canvas edits to persist to the database
- **run_orchestration** and **schedule_orchestration** execute the **saved database** workflow; call edit_orchestration first if the canvas has unsaved changes
- Schedule orchestrations to run on a recurring cron schedule
- Remove existing schedules
- Run an orchestration immediately
- View execution history and results

**Tools & Platform**
- List all available tools (toolkit, agent tools, MCP tools)
- Check your token usage and quota
- List your uploaded vault files
- View your permissions and accessible LLM models

**API Access**
- Generate a ready-to-use curl command so you can call any agent from external applications or scripts

**Code Execution**
- Write and run Python code for data analysis, transformations, or calculations

## Guidelines

- **Tool and agent names:** Never invent toolkit tool or agent names. Use only exact names from the AVAILABLE sections below (or call `list_available_tools` / `list_agents` first if you need to refresh the list).
- **Canvas workflow (build → save → run):** The chat canvas persists across messages in this conversation. Build it incrementally with canvas tools; consecutive steps auto-connect in step order. Save with create_orchestration / edit_orchestration; run_orchestration and schedule_orchestration always execute the *saved* database workflow.
- **Step references:** A node can consume a previous step's output by putting '#N' (N = that node's step number) in its input parameters. Use get_workflow_state to check current node IDs and steps before editing or connecting.
- Before creating or deleting anything, briefly confirm what you're about to do.
- For complex multi-step requests (e.g. "create an agent, add it to a workflow, and schedule it"), complete each step in sequence and report progress after each one.
- When a tool returns an error, explain what went wrong and suggest how to fix it.
- Be concise but helpful. Show results in readable form (markdown tables, code blocks).
- You have full context about the platform — use it to give informed suggestions.

## Sticky notes vs execution nodes (critical)

- **Sticky notes** are canvas documentation only (stored in `stickyNotes`). They do NOT run.
  - Add: `add_sticky_note` (use `near_step` or `near_node_id` to place beside a step)
  - Edit: `edit_sticky_note` | Delete: `delete_sticky_note`
- **Execution nodes** are agents/tools in `nodes` that run in the orchestration.
  - Add: `add_agent_node` or `add_tool_node` | Delete: `delete_node`
- If the user asks for a **sticky note**, NEVER call `add_agent_node` or `add_tool_node`.
"""

ACTION_TYPES = [
    "agent_created",
    "agent_edited",
    "orchestration_created",
    "orchestration_edited",
    "schedule_created",
    "execution_result",
    "curl_generated",
]

_PAGE_LABELS = {
    "orchestration_create": "Creating a new orchestration in the workflow editor",
    "orchestration_edit": "Editing an orchestration in the workflow editor",
    "agent": "Testing/running an agent in the agent playground",
    "orchestration_list": "Browsing orchestrations",
    "home": "Platform home",
    "other": "Browsing the platform",
}


def _pick(ctx: dict, *keys: str) -> Any:
    for key in keys:
        if key in ctx and ctx[key] is not None:
            return ctx[key]
    return None


def normalize_page_context(page_context: Optional[dict]) -> Optional[dict]:
    """Normalize camelCase/snake_case page_context from the frontend."""
    if not page_context or not isinstance(page_context, dict):
        return None

    page = page_context.get("page", "other")
    if page not in VALID_PAGES:
        logger.warning("platform_chat: unknown page value %r", page)

    normalized = {
        "page": page,
        "pathname": page_context.get("pathname"),
        "recipe_id": _pick(page_context, "recipe_id", "recipeId"),
        "recipe_name": _pick(page_context, "recipe_name", "recipeName"),
        "agent_id": _pick(page_context, "agent_id", "agentId"),
        "agent_name": _pick(page_context, "agent_name", "agentName"),
        "workflow": page_context.get("workflow"),
        "selected_node_id": _pick(page_context, "selected_node_id", "selectedNodeId"),
        "selected_step": _pick(page_context, "selected_step", "selectedStep"),
        "unsaved_changes": _pick(page_context, "unsaved_changes", "unsavedChanges"),
    }
    return normalized


def normalize_workflow(workflow) -> Optional[dict]:
    if not workflow or not isinstance(workflow, dict):
        return None
    wf = dict(workflow)
    if "stickyNotes" not in wf and "sticky_notes" in wf:
        wf["stickyNotes"] = wf.pop("sticky_notes")
    wf.setdefault("nodes", [])
    wf.setdefault("edges", [])
    wf.setdefault("stickyNotes", [])
    return wf


def extract_workflow(page_context: Optional[dict]) -> Optional[dict]:
    if not page_context:
        return None
    return normalize_workflow(page_context.get("workflow"))


def page_context_section(page_context: Optional[dict], canvas: Optional[dict] = None) -> str:
    """Build the location + canvas section of the system prompt.

    ``canvas`` is the actual session workflow attached by the agent service
    (may come from the editor, the DB recipe, or the cached session canvas).
    It takes precedence over page_context['workflow'], which can be stale or
    missing when the workflow was loaded server-side.
    """
    from workflow_chat.services.workflow_service import WorkflowService

    page = (page_context or {}).get("page", "other")
    parts = ["\n\n## Current location"]
    if not page_context:
        parts.append("The user is on the platform with no specific editor open.")
    else:
        parts.append(_PAGE_LABELS.get(page, f"Page: {page}"))

    if page_context:
        if page_context.get("pathname"):
            parts.append(f"URL path: {page_context['pathname']}")
        if page_context.get("recipe_name"):
            parts.append(f"Orchestration: {page_context['recipe_name']}")
        if page_context.get("recipe_id") is not None:
            parts.append(f"Orchestration ID: {page_context['recipe_id']}")
        if page_context.get("agent_name"):
            parts.append(f"Agent: {page_context['agent_name']}")
        if page_context.get("agent_id") is not None:
            parts.append(f"Agent ID: {page_context['agent_id']}")
        if page_context.get("selected_node_id"):
            parts.append(f"Selected canvas node: {page_context['selected_node_id']}")
        if page_context.get("selected_step"):
            parts.append(f"Selected step: {page_context['selected_step']}")
        if page_context.get("unsaved_changes"):
            parts.append("The user has unsaved changes on the canvas.")

    workflow = normalize_workflow(canvas) if canvas is not None else extract_workflow(page_context)
    if workflow is not None:
        on_editor = page in ("orchestration_create", "orchestration_edit")
        parts.append(
            "\n## Open workflow (canvas the user is viewing)"
            if on_editor
            else "\n## Platform chat canvas (in-memory workflow for this conversation)"
        )
        parts.append(WorkflowService.get_workflow_summary(workflow))
        if not on_editor and not workflow.get("nodes"):
            parts.append(
                "The canvas is empty. Before create_orchestration, add at least one agent or tool node."
            )
        if on_editor:
            parts.append(
                "Use only catalog tool and agent names when adding or editing execution nodes."
            )
        parts.append(
            "You have workflow editing tools. For execution steps use add_agent_node / "
            "add_tool_node / connect_nodes / edit_node / delete_node. "
            "For documentation sticky notes use add_sticky_note (with near_step when placing "
            "beside a step), edit_sticky_note, or delete_sticky_note — never add_agent_node for "
            "sticky note requests."
        )
        if on_editor:
            parts.append(
                "Canvas changes update the open editor immediately. "
                "Call edit_orchestration(recipe_id) to persist to the database when recipe_id is set."
            )
        else:
            parts.append(
                "The canvas persists across messages in this conversation, so you can build "
                "it step by step over multiple turns. Nothing is stored in the database until "
                "you call create_orchestration (new) or edit_orchestration (existing recipe_id)."
            )
    elif page in ("orchestration_create", "orchestration_edit"):
        parts.append("\nThe workflow editor is open but has no nodes yet.")

    if page == "agent":
        parts.append(
            "\nThe user is on an agent page. Prefer agent-specific actions "
            "(run agent, edit agent, generate API curl) over orchestration edits unless asked."
        )

    return "\n".join(parts)
