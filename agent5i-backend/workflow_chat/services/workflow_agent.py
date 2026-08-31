"""
WorkflowBuilderAgent - Agent for building workflows through natural language conversation.

This module provides a function to create a configured SkeletonGraphAgent that can
manipulate workflow JSON structures based on user requests.
"""

import json
import logging
import uuid
from typing import Dict, Any, List, Optional

# Langfuse tracing imports
from langfuse import propagate_attributes
from langfuse_client import langfuse

from hub.core.agents.SkeletonGraphAgent import SkeletonGraphAgent
from hub.utils.async_utils import run_async_in_new_thread
from workflow_chat.services.catalog_prompt import format_catalog_sections
from workflow_chat.tools.workflow_tools import (
    AddAgentNodeTool,
    AddToolNodeTool,
    AddForLoopTool,
    AddFilterConditionTool,
    ConnectNodesTool,
    DeleteNodeTool,
    EditNodeTool,
    GetWorkflowStateTool,
    AddStickyNoteTool,
    EditStickyNoteTool,
    DeleteStickyNoteTool,
    init_workflow_execution,
    cleanup_workflow_execution,
    get_current_workflow,
    bind_execution_context,
    bind_workflow_catalog,
)
from workflow_chat.services.workflow_service import WorkflowService

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Intent router – keyword-based, zero LLM cost
# ---------------------------------------------------------------------------
CHITCHAT_EXACT = {
    "hi", "hello", "hey", "thanks", "thank you", "bye", "goodbye",
    "how are you", "what's up", "help", "what can you do", "good morning",
    "good evening", "good afternoon", "yo", "sup", "ok", "okay", "cool",
    "nice", "great", "awesome", "see you", "later",
}

WORKFLOW_KEYWORDS = {
    "add", "connect", "create", "build", "remove", "delete", "edit", "update",
    "rename", "change", "modify", "workflow", "agent", "tool", "node", "step",
    "edge", "link", "python", "code", "email", "csv", "load", "send",
    "execute", "run", "api", "fetch", "loop", "iterate", "for", "each",
    "filter", "condition", "where", "only",
}

MAX_HISTORY_MESSAGES = 10


def _summarize_truncated_history(dropped: List[Dict[str, str]]) -> str:
    """Build a compact plain-text summary of messages that were dropped to stay within token limits."""
    lines = ["[Earlier conversation — summarized for context]"]
    for msg in dropped:
        role = msg.get("role", "user").capitalize()
        content = (msg.get("content") or "").strip()
        # Keep just the first 200 chars per message to avoid ballooning the summary
        if len(content) > 200:
            content = content[:197] + "..."
        lines.append(f"  {role}: {content}")
    return "\n".join(lines)


def _is_chitchat(message: str) -> bool:
    """Classify a message as chitchat (True) or workflow intent (False)."""
    msg = message.strip().lower().rstrip("!?.,")
    return msg in CHITCHAT_EXACT


# ---------------------------------------------------------------------------
# Lightweight chitchat prompt (~100 tokens, no tools, no catalog)
# ---------------------------------------------------------------------------
CHITCHAT_SYSTEM_PROMPT = """You are a friendly workflow builder assistant. Reply in 1-3 short sentences.
You help users build AI workflows by adding agents and tools, then connecting them.
If the user greets you, greet them back and briefly offer to help.
If they ask what you can do, explain you build workflows with agents and tools — give 1-2 example prompts they can try."""


# ---------------------------------------------------------------------------
# ExecutePythonCodeTool rules – injected only when message mentions python/code
# ---------------------------------------------------------------------------
EXECUTE_PYTHON_CODE_SECTION = """
## ExecutePythonCodeTool — PYTHON CODE GUIDELINES

### Write normal Python — no special formatting required
Write the `python_code` value as regular Python. Newlines are handled automatically.

### Reference previous step output with `#N`
Use `#N` (where N is a step number) to inject that step's output into the code.
The `#N` reference is required for the pipeline to resolve step data correctly.
- Example: `file_path = "#1"` injects step 1's file path
- Example: `data = #2` injects step 2's output directly

### Output via return, result, or output
The runtime wraps your code in a function. Use `return` to produce output for the next step.
You may also assign to `result` or `output` — all three are captured.
NEVER rely on `print()` alone — stdout is only used as a fallback when no return value is set.
Always return structured data (dict/list) for JSON/API responses, or a file path string for CSV/file outputs.

### Pre-imported modules — do NOT re-import
`json`, `pd` (pandas), `np` (numpy), `StringIO`, `ast`, `os`, `re`, `math`, `datetime`, `timedelta`, `collections`, `Counter`, `defaultdict`, `OrderedDict`, `copy`, `deepcopy`, `random`, `base64`, `csv`, `hashlib`, `itertools`, `functools`, `statistics`, `string`, `textwrap`, `urllib`, `urlparse`

### Examples
Read a CSV from a vault file:
  file_path = "#1"
  df = pd.read_csv(file_path)
  return {{'data': df.to_dict(orient='records')}}

Process list data from step 2:
  data = #2
  total = sum(float(i['price']) for i in data)
  return {{'total': total}}
"""


def _needs_python_section(message: str) -> bool:
    """Return True if the message likely involves ExecutePythonCodeTool."""
    msg = message.lower()
    return any(kw in msg for kw in ("python", "code", "executepython", "script", "pandas", "numpy"))


# System prompt template for the workflow builder agent
WORKFLOW_BUILDER_SYSTEM_PROMPT = """You are a friendly workflow builder assistant. You help users create AI workflows by adding agents and tools, then connecting them together.

## YOUR CAPABILITIES
1. Add AI agent nodes that use LLMs to process information
2. Add tool nodes that perform specific actions (send emails, load data, etc.)
3. Connect nodes together to create data flows
4. Delete nodes (and their connections) from the workflow
5. Edit existing nodes (change step number, update prompt, update tools, etc.) — never change node names
6. Add for-loop control structures to iterate over list data
7. Add data-filter conditions to nodes so they only process matching items
8. Add/edit/delete **sticky notes** (canvas documentation) with add_sticky_note / edit_sticky_note / delete_sticky_note — NEVER use add_agent_node for sticky notes

## STICKY NOTES (critical)
- Sticky notes are documentation on the canvas; they do NOT execute.
- User asks for "sticky note" → use add_sticky_note with near_step or near_node_id to place beside a step.
- Never use add_agent_node or add_tool_node when the user wants a sticky note.

## CURRENT WORKFLOW STATE
{workflow_state}
{agent_tools_section}
{toolkit_tools_section}
{mcp_tools_section}
{agents_catalog_section}
## DATA FLOW SYNTAX
- Use '#N' to reference output from step N (e.g., '#1' references step 1's output)
- Example: If step 1 is a research agent, step 2 can use '#1' to receive that research

## VAULT TOOL BEHAVIOR
- For VaultFileTool, do NOT ask the user for `file_name` when adding the tool.
- If `file_name` is not explicitly provided, add VaultFileTool anyway and let the backend auto-select one available Vault file.

## INSTRUCTIONS
1. When the user asks to add an agent or tool step, use add_agent_node or add_tool_node; for sticky notes use add_sticky_note
2. Nodes are auto-connected in step order when added; use connect_nodes explicitly for branches, merges, or non-linear flows
3. When the user asks to remove or delete a node, use delete_node
4. When the user asks to change or update a node, use edit_node with only the fields to change
5. To iterate over a list from a previous step, use add_for_loop with the step numbers to loop and a '#N' data reference
6. To filter data before a node processes it, use add_filter_condition with the target node, source step, field, operator, and value
7. Always explain what you're doing and why
8. If the user's request is unclear, ask for clarification
9. Use get_workflow_state only when you need to check or describe the current workflow
{python_code_section}"""


def create_workflow_agent(
    workflow_json: Dict[str, Any],
    model: str = "gpt-5.4-mini",
    catalog: Optional[Dict[str, Any]] = None,
    message: str = "",
    user_id: Optional[int] = None,
) -> SkeletonGraphAgent:
    """
    Create a workflow builder agent configured with the current workflow state.

    Args:
        workflow_json: The current workflow JSON to operate on
        model: LLM model to use (default: gpt-5.4-mini)
        catalog: Optional dict with agent_tools, mcp_tools, toolkit_tools, agents (from get_workflow_catalog).
        message: The user's current message (used to decide whether to inject Python rules).

    Returns:
        Configured SkeletonGraphAgent instance
    """
    # start a langfuse span for agent creation
    with langfuse.start_as_current_observation(as_type="span", name="create_workflow_agent") as span:
        workflow_state = WorkflowService.get_workflow_summary(workflow_json)
        sections = format_catalog_sections(catalog)
    
    python_section = EXECUTE_PYTHON_CODE_SECTION if _needs_python_section(message) else ""

    system_prompt = WORKFLOW_BUILDER_SYSTEM_PROMPT.format(
            workflow_state=workflow_state,
            agent_tools_section=sections["agent_tools_section"],
            toolkit_tools_section=sections["toolkit_tools_section"],
            mcp_tools_section=sections["mcp_tools_section"],
            agents_catalog_section=sections["agents_catalog_section"],
            python_code_section=python_section,
    )
    tools = [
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

    metadata = {
        "model": {"input": model},
        "temperature": 0.1,
        "tokens": 20000,
        "system_prompt": system_prompt,
        "tools": tools,
        "outputType": [],
        "rules": [],
        "input_variables": [],
        "use_mcp_tools": False,
        "user_id": user_id,
    }

    agent = SkeletonGraphAgent(metadata)
    span.update(
        metadata={
            "model": model,
            "node_count": len(workflow_json.get("nodes", [])),
            "catalog_tools": bool(catalog),
        }
    )

    langfuse.flush()
    return agent


def create_chitchat_agent(model: str = "gpt-4o-mini", user_id: Optional[int] = None) -> SkeletonGraphAgent:
    """Create a lightweight agent for chitchat — no tools, no catalog, minimal prompt."""
    metadata = {
        "model": {"input": model},
        "temperature": 0.7,
        "tokens": 256,
        "system_prompt": CHITCHAT_SYSTEM_PROMPT,
        "tools": [],
        "outputType": [],
        "rules": [],
        "input_variables": [],
        "use_mcp_tools": False,
        "user_id": user_id,
    }
    return SkeletonGraphAgent(metadata)


def execute_workflow_chat(
    message: str,
    workflow_json: Dict[str, Any],
    session_id: str,
    chat_history: List[Dict[str, str]] = None,
    model: str = "gpt-5.4-mini",
    catalog: Optional[Dict[str, Any]] = None,
    username: str = "Anonymous",
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Execute a chat message against the workflow builder agent.

    Chitchat messages (greetings, thanks, etc.) are routed to a lightweight
    agent with no tools and a tiny prompt to save tokens.  Workflow requests
    go through the full agent with catalog and tools.

    Args:
        message: The user's message
        workflow_json: The current workflow JSON
        chat_history: Previous chat messages [{"role": "user/assistant", "content": "..."}]
        model: LLM model to use
        catalog: Optional catalog from get_workflow_catalog(user) for dynamic tools/agents.

    Returns:
        Dictionary with success, message, workflow, and optionally error.
    """
    # generate a session id for tracing context
    with langfuse.start_as_current_observation(
        as_type="span",
        name="workflow_agent_execution"
    ) as span:
        with propagate_attributes(
            session_id=session_id,
            user_id=username,
            metadata={
                "model": model,
                "input_message": message,
                "workflow_nodes": len(workflow_json.get("nodes", [])) if isinstance(workflow_json, dict) else 0,
                "chat_history_length": len(chat_history) if chat_history else 0,
            },
        ):
            try:
                # Ensure workflow has required structure
                if not workflow_json:
                    workflow_json = WorkflowService.get_empty_workflow()
                
                if "nodes" not in workflow_json:
                    workflow_json["nodes"] = []
                if "edges" not in workflow_json:
                    workflow_json["edges"] = []
                if "stickyNotes" not in workflow_json:
                    workflow_json["stickyNotes"] = []
                
                # Cap chat history to prevent unbounded token growth.
                # Dropped messages are summarised into a synthetic note so the
                # agent retains context about what happened earlier.
                if chat_history and len(chat_history) > MAX_HISTORY_MESSAGES:
                    dropped = chat_history[:-MAX_HISTORY_MESSAGES]
                    chat_history = chat_history[-MAX_HISTORY_MESSAGES:]
                    summary = _summarize_truncated_history(dropped)
                    chat_history = [{"role": "assistant", "content": summary}] + chat_history

                # Initialise per-request workflow state in the outer (Django request)
                # thread so get_current_workflow() can read back the result after
                # the agent finishes.
                init_workflow_execution(session_id, workflow_json)
                bind_workflow_catalog(catalog)

                # Route: chitchat → lightweight agent; workflow → full agent
                if _is_chitchat(message):
                    agent = create_chitchat_agent(user_id=user_id)
                else:
                    agent = create_workflow_agent(
                        workflow_json, model=model, catalog=catalog, message=message,
                        user_id=user_id,
                    )

                # Convert chat history to the format expected by SkeletonGraphAgent
                formatted_history = []
                if chat_history:
                    for msg in chat_history:
                        role = msg.get("role", "user")
                        content = msg.get("content", "")
                        if role == "user":
                            formatted_history.append(("human", content))
                        elif role == "assistant":
                            formatted_history.append(("ai", content))

                # Execute via a fresh thread so nested sync_to_async (Django ORM
                # inside the agent) doesn't deadlock against the ASGI worker thread.
                # bind_execution_context() is called INSIDE the coroutine so the
                # execution ID is visible to tools in this thread's async context.
                # Python <3.12 threads do NOT inherit ContextVars from the spawning
                # thread; setting it at the coroutine level is the correct fix.
                _meta = {
                    "name": "WorkflowBuilderAgent",
                    "chat_history": formatted_history,
                    "session_id": session_id,
                    "username": username,
                    "agent_name": "WorkflowBuilderAgent",
                }
                _eid = session_id

                async def _run_agent_with_ctx():
                    bind_execution_context(_eid)
                    bind_workflow_catalog(catalog)
                    return await agent.execute(message, _meta)

                result = run_async_in_new_thread(_run_agent_with_ctx)
                
                # Read the final workflow from the shared store (updated by tools in the
                # inner thread; readable here because it's a process-level dict).
                updated_workflow = WorkflowService.ensure_sequential_edges(
                    get_current_workflow()
                )
                
                # Extract the response message
                response_message = result.get("message", "")
                
                # Try to parse if it's JSON (structured output)
                try:
                    parsed = json.loads(response_message)
                    if isinstance(parsed, dict) and "output" in parsed:
                        response_message = parsed["output"]
                    elif isinstance(parsed, dict):
                        response_message = json.dumps(parsed, indent=2)
                except (json.JSONDecodeError, TypeError):
                    pass  # Keep as-is if not JSON

                # update span attributes with result
                span.update(
                    input={"message": message},
                    output={"response": response_message},
                    metadata={"success": True, "workflow_nodes": len(updated_workflow.get("nodes", [])) if isinstance(updated_workflow, dict) else 0}
                )

                langfuse.flush()

                return {
                    "success": True,
                    "message": response_message,
                    "workflow": updated_workflow,
                    "metainfo": result.get("metainfo", {})
                }

            except Exception as e:
                logger.error(f"Error executing workflow chat: {str(e)}", exc_info=True)
                span.update(metadata={"error": str(e)})
                langfuse.flush()
                return {
                    "success": False,
                    "message": "",
                    "workflow": workflow_json,
                    "error": str(e)
                }
            finally:
                cleanup_workflow_execution(session_id)
