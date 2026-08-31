"""
Workflow Builder Tools - LangChain tools for manipulating workflow JSON structures.

These tools are used by the WorkflowBuilderAgent to add nodes and connect them
based on user requests in natural language. Tool and agent lists are driven by
the catalog (agent_tools, mcp_tools, toolkit_tools from api/tools/ and api/agents/).
"""

import asyncio
import copy
import logging
import threading
import contextvars
import random
from typing import Optional, List, Dict, Any, Type
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from workflow_chat.services.workflow_service import WorkflowService

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Workflow state store
#
# We can't use threading.local() because agent.execute() runs in a *different*
# thread (spawned by run_async_in_new_thread). Tools update state there;
# get_current_workflow() is called back in the outer Django request thread.
#
# Solution: a ContextVar carries the per-request execution ID.  The actual
# workflow data lives in a process-level dict keyed by that ID, visible across
# threads.  Since Python <3.12 threads do NOT inherit ContextVars automatically,
# callers must call bind_execution_context(execution_id) at the top of the
# coroutine passed to run_async_in_new_thread.  The outer Django request thread
# still calls init_workflow_execution() so that get_current_workflow() works
# after run_async_in_new_thread returns.
# ---------------------------------------------------------------------------

_execution_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "wf_execution_id", default=""
)
_catalog_var: contextvars.ContextVar[Optional[Dict[str, Any]]] = contextvars.ContextVar(
    "wf_catalog", default=None
)
_workflow_store: Dict[str, Dict[str, Any]] = {}
_canvas_meta_store: Dict[str, Dict[str, Any]] = {}
_store_lock = threading.Lock()


def init_workflow_execution(execution_id: str, workflow: Dict[str, Any]) -> None:
    """Set up per-request workflow state. Call BEFORE agent.execute()."""
    _execution_id_var.set(execution_id)
    with _store_lock:
        _workflow_store[execution_id] = copy.deepcopy(workflow)
        _canvas_meta_store[execution_id] = {}


def cleanup_workflow_execution(execution_id: str) -> None:
    """Remove the workflow entry after the request completes."""
    with _store_lock:
        _workflow_store.pop(execution_id, None)
        _canvas_meta_store.pop(execution_id, None)


def set_canvas_meta(key: str, value: Any) -> None:
    """Attach metadata (e.g. which recipe the canvas belongs to) to this execution's canvas."""
    eid = _execution_id_var.get()
    if not eid:
        return
    with _store_lock:
        _canvas_meta_store.setdefault(eid, {})[key] = value


def get_canvas_meta(key: str, default: Any = None) -> Any:
    """Read canvas metadata for the current execution."""
    eid = _execution_id_var.get()
    if not eid:
        return default
    with _store_lock:
        return _canvas_meta_store.get(eid, {}).get(key, default)


def bind_workflow_catalog(catalog: Optional[Dict[str, Any]]) -> None:
    """Bind the workflow catalog for the current request (used by canvas validation)."""
    _catalog_var.set(catalog)


def get_workflow_catalog_context() -> Optional[Dict[str, Any]]:
    """Return the catalog bound for the current workflow session."""
    return _catalog_var.get()


def bind_execution_context(execution_id: str) -> None:
    """
    Re-set the execution ID in the current async/thread context.

    Call this at the top of any coroutine passed to run_async_in_new_thread so
    that tool calls (which read _execution_id_var) can find the correct store
    key.  Python <3.12 threads do not inherit ContextVars from the spawning
    thread, so without this the tools see an empty execution_id and silently
    operate on a throw-away workflow copy that is never stored back.
    """
    _execution_id_var.set(execution_id)


def set_current_workflow(workflow: Dict[str, Any]) -> None:
    """Update the workflow for the current execution."""
    eid = _execution_id_var.get()
    if not eid:
        logger.warning("set_current_workflow called without an active execution_id")
        return
    with _store_lock:
        _workflow_store[eid] = copy.deepcopy(workflow)


def get_current_workflow() -> Dict[str, Any]:
    """Return the current workflow for this execution (safe across threads)."""
    eid = _execution_id_var.get()
    if not eid:
        return {"nodes": [], "edges": [], "stickyNotes": []}
    with _store_lock:
        return copy.deepcopy(_workflow_store.get(eid, {"nodes": [], "edges": [], "stickyNotes": []}))


def _update_workflow(
    new_workflow: Dict[str, Any],
    tool_name: str,
    catalog: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """
    Persist updated workflow after structural validation.

    Catalog name checks run at add/edit tool call time and on orchestration
    persist — not here, so existing canvas nodes are not rejected mid-edit.

    Returns an error message for the LLM if validation fails, None on success.
    """
    del catalog  # reserved for call-site compatibility
    validation = WorkflowService.validate_workflow(new_workflow)
    if not validation["valid"]:
        return (
            f"Error: invalid workflow structure after {tool_name}: "
            f"{'; '.join(validation['errors'])}"
        )

    set_current_workflow(new_workflow)
    return None


def _catalog_toolkit_names(catalog: Optional[Dict[str, Any]]) -> Optional[set]:
    if not catalog or not catalog.get("toolkit_tools"):
        return None
    return {t["name"] for t in catalog["toolkit_tools"] if t.get("name")}


def _catalog_agent_names(catalog: Optional[Dict[str, Any]]) -> Optional[set]:
    if not catalog:
        return None
    names = set()
    for cat in catalog.get("agents", []):
        for a in cat.get("agents", []):
            if a.get("name"):
                names.add(a["name"])
    return names or None


def _catalog_allowed_agent_tools(catalog: Optional[Dict[str, Any]]) -> Optional[set]:
    if not catalog:
        return None
    names = set()
    for t in catalog.get("agent_tools", []):
        if t.get("name"):
            names.add(t["name"])
    for t in catalog.get("mcp_tools", []):
        if t.get("name"):
            names.add(t["name"])
    return names or None


def _validate_agent_tools_list(
    tools: Optional[List[str]],
    catalog: Optional[Dict[str, Any]],
) -> Optional[str]:
    if not tools:
        return None
    allowed = _catalog_allowed_agent_tools(catalog)
    if allowed is None:
        return None
    invalid = [t for t in tools if t not in allowed]
    if not invalid:
        return None
    sample = ", ".join(sorted(allowed)[:8])
    return (
        f"Error: invalid agent tool name(s): {', '.join(invalid)}. "
        f"Use names from AVAILABLE AGENT TOOLS or MCP TOOLS (e.g. {sample})."
    )


def _default_agent_tools_description() -> str:
    return "List of tool names the agent can use. Use only names from the AVAILABLE AGENT TOOLS list in the system prompt."


def _default_toolkit_tools_description() -> str:
    return "Name of the toolkit tool. Use only a name from the AVAILABLE TOOLKIT TOOLS list in the system prompt."


class AddAgentNodeInput(BaseModel):
    """Input schema for AddAgentNodeTool."""
    name: str = Field(
        description="Exact agent name from the AVAILABLE AGENTS section in the system prompt"
    )
    description: str = Field(default="", description="Brief description of what the agent does")
    system_prompt: str = Field(description="The system prompt that defines the agent's behavior and instructions")
    tools: Optional[List[str]] = Field(
        default=None,
        description=_default_agent_tools_description(),
    )
    output_fields: Optional[List[Dict[str, str]]] = Field(
        default=None,
        description="List of output field definitions. Each should have 'outputKey', 'outputKeyType' (str/dict/list/bool), and 'outputDescription'"
    )
    model: str = Field(default="gpt-5.1-chat", description="LLM model to use (gpt-5.1-chat, gpt-4o, gpt-4o-mini, gpt-4.1)")


class AddAgentNodeTool(BaseTool):
    """Tool to add an AI agent node to the workflow."""

    name: str = "add_agent_node"
    description: str = """Add an AI agent node to the workflow. Use this when the user wants to add an agent that can process information using an LLM and optionally use tools. Required: name and system_prompt. Optional: description, tools (list of agent tool names from the system prompt), output_fields, model."""
    args_schema: Type[BaseModel] = AddAgentNodeInput

    _catalog: Optional[Dict[str, Any]] = None

    def __init__(self, catalog: Optional[Dict[str, Any]] = None, **kwargs):
        super().__init__(**kwargs)
        object.__setattr__(self, "_catalog", catalog)

    def _run(
        self,
        name: str,
        system_prompt: str,
        description: str = "",
        tools: Optional[List[str]] = None,
        output_fields: Optional[List[Dict[str, str]]] = None,
        model: str = "gpt-5.1-chat",
    ) -> str:
        try:
            allowed = _catalog_agent_names(self._catalog)
            if allowed is not None and name not in allowed:
                sample = ", ".join(sorted(allowed)[:8])
                return (
                    f"Error: agent '{name}' is not in the workflow catalog. "
                    f"Use one of the available agents from the catalog (e.g. {sample})."
                )
            tools_err = _validate_agent_tools_list(tools, self._catalog)
            if tools_err:
                return tools_err
            output_type = None
            if output_fields:
                output_type = [
                    {
                        "outputKey": f.get("outputKey", f.get("key", "output")),
                        "outputKeyType": f.get("outputKeyType", f.get("type", "str")),
                        "outputDescription": f.get("outputDescription", f.get("description", "")),
                    }
                    for f in output_fields
                ]

            updated = WorkflowService.add_agent_node(
                workflow=get_current_workflow(),
                name=name,
                system_prompt=system_prompt,
                description=description,
                tools=tools,
                output_type=output_type,
                model=model,
            )
            err = _update_workflow(updated, "add_agent_node", catalog=self._catalog)
            if err:
                return err

            wf = updated if isinstance(updated, dict) else get_current_workflow()
            nodes = wf.get("nodes", []) if isinstance(wf, dict) else []
            if not nodes:
                return (
                    f"Added agent node '{name}', but could not read the final workflow state. "
                    "Please run get_workflow_state and continue."
                )
            node_id = nodes[-1]["id"]
            tools_str = f" with tools: {', '.join(tools)}" if tools else ""
            return (
                f"Successfully added agent node '{name}' (ID: {node_id}){tools_str}. "
                f"The workflow now has {len(nodes)} node(s)."
            )
        except Exception as e:
            return f"Error adding agent node: {str(e)}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class AddToolNodeInput(BaseModel):
    """Input schema for AddToolNodeTool."""
    tool_name: str = Field(
        description=_default_toolkit_tools_description(),
    )
    description: str = Field(default="", description="Description of what this tool node does in the workflow")
    input_params: Optional[Dict[str, str]] = Field(
        default=None,
        description=(
            "Input parameters for the tool as a dict of {param_name: value}. "
            "Use '#N' to reference output from step N. "
            "For ExecutePythonCodeTool, write the 'python_code' value as normal Python — "
            "newlines and indentation are preserved as-is."
        )
    )


class AddToolNodeTool(BaseTool):
    """Tool to add a toolkit tool node to the workflow."""

    name: str = "add_tool_node"
    description: str = (
        "Add a toolkit tool node to the workflow. Use this for standalone tools. "
        "Use only tool names from the AVAILABLE TOOLKIT TOOLS list in the system prompt. "
        "Use '#N' syntax in input_params to reference output from step N. "
        "For ExecutePythonCodeTool, write python_code as normal Python — "
        "newlines and indentation are stored exactly as written."
    )
    args_schema: Type[BaseModel] = AddToolNodeInput
    _catalog: Optional[Dict[str, Any]] = None

    def __init__(self, catalog: Optional[Dict[str, Any]] = None, **kwargs):
        super().__init__(**kwargs)
        object.__setattr__(self, "_catalog", catalog)

    def _get_catalog_entry(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """Return the full catalog entry for a toolkit tool."""
        if not self._catalog or not self._catalog.get("toolkit_tools"):
            return None
        for t in self._catalog["toolkit_tools"]:
            if t["name"] == tool_name:
                return t
        return None

    def _get_catalog_params(self, tool_name: str) -> Optional[List[Dict[str, Any]]]:
        """Return canonical input_params from the catalog, preserving all DB fields."""
        entry = self._get_catalog_entry(tool_name)
        if entry is None:
            return None
        params = entry.get("input_params") or []
        if not params:
            return None
        # Ensure each param has 'input' set (empty string by default)
        return [{**p, "input": p.get("input", "")} for p in params if p.get("name")]

    def _run(
        self,
        tool_name: str,
        description: str = "",
        input_params: Optional[Dict[str, str]] = None,
    ) -> str:
        try:
            allowed_toolkit = _catalog_toolkit_names(self._catalog)
            if allowed_toolkit is not None and tool_name not in allowed_toolkit:
                sample = ", ".join(sorted(allowed_toolkit)[:8])
                return (
                    f"Error: tool '{tool_name}' is not in the workflow catalog. "
                    f"Use one of the available toolkit tools (e.g. {sample})."
                )

            # Pull the full DB entry so we can forward status, image_url, output_params, db_id
            catalog_entry = self._get_catalog_entry(tool_name)
            canonical_params = self._get_catalog_params(tool_name)

            if not canonical_params and allowed_toolkit is None:
                try:
                    from hub.core.toolkit.toolkit import get_tool_input_params_from_hub
                    canonical_params = get_tool_input_params_from_hub(tool_name) or None
                except Exception:
                    pass

            # Merge LLM-supplied values into the canonical param list
            if input_params and canonical_params:
                canonical_by_name = {p["name"]: dict(p) for p in canonical_params}
                for param_name, param_value in input_params.items():
                    if param_name in canonical_by_name:
                        canonical_by_name[param_name]["input"] = param_value
                    else:
                        canonical_by_name[param_name] = {
                            "name": param_name,
                            "input": param_value,
                            "title": param_name.replace("_", " ").title(),
                            "field_type": "text",
                            "description": "",
                            "placeholder": "",
                        }
                params_list = list(canonical_by_name.values())
            elif canonical_params:
                params_list = canonical_params
            elif input_params:
                params_list = [
                    {
                        "name": k,
                        "input": v,
                        "title": k.replace("_", " ").title(),
                        "field_type": "text",
                        "description": "",
                        "placeholder": "",
                    }
                    for k, v in input_params.items()
                ]
            else:
                params_list = None

            # VaultFileTool supports listing when file_name is empty, but for workflow
            # creation we prefer auto-selecting one available Vault file so the node is
            # immediately runnable without extra follow-up prompts.
            if tool_name == "VaultFileTool" and params_list:
                file_param = next((p for p in params_list if p.get("name") == "file_name"), None)
                if file_param and not str(file_param.get("input", "")).strip():
                    values = file_param.get("values") or []
                    if isinstance(values, list) and values:
                        file_param["input"] = random.choice(values)

            updated = WorkflowService.add_tool_node(
                workflow=get_current_workflow(),
                tool_name=tool_name,
                description=description or (catalog_entry.get("description", "") if catalog_entry else ""),
                input_params=params_list,
                output_params=catalog_entry.get("output_params") if catalog_entry else None,
                db_id=catalog_entry.get("id") if catalog_entry else None,
                status=catalog_entry.get("status", "approved") if catalog_entry else "approved",
                image_url=catalog_entry.get("image_url", "") if catalog_entry else "",
            )
            err = _update_workflow(updated, "add_tool_node", catalog=self._catalog)
            if err:
                return err

            wf = updated if isinstance(updated, dict) else get_current_workflow()
            nodes = wf.get("nodes", []) if isinstance(wf, dict) else []
            if not nodes:
                return (
                    f"Added tool node '{tool_name}', but could not read the final workflow state. "
                    "Please run get_workflow_state and continue."
                )
            node_id = nodes[-1]["id"]
            return (
                f"Successfully added tool node '{tool_name}' (ID: {node_id}). "
                f"The workflow now has {len(nodes)} node(s)."
            )
        except Exception as e:
            return f"Error adding tool node: {str(e)}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class ConnectNodesInput(BaseModel):
    """Input schema for ConnectNodesTool."""
    source_node_id: str = Field(description="ID of the source node (where the connection starts)")
    target_node_id: str = Field(description="ID of the target node (where the connection ends)")


class ConnectNodesTool(BaseTool):
    """Tool to connect two nodes with an edge."""

    name: str = "connect_nodes"
    description: str = (
        "Connect two nodes in the workflow with an edge. This creates a data flow from the "
        "source node to the target node. The target node can reference the source node's output "
        "using '#N' syntax where N is the source node's step number.\n\n"
        "Example: If you connect node 1 to node 2, node 2 can use '#1' in its input parameters "
        "to receive node 1's output."
    )
    args_schema: Type[BaseModel] = ConnectNodesInput

    def _run(self, source_node_id: str, target_node_id: str) -> str:
        try:
            updated = WorkflowService.connect_nodes(
                workflow=get_current_workflow(),
                source_id=source_node_id,
                target_id=target_node_id,
            )
            err = _update_workflow(updated, "connect_nodes")
            if err:
                return err
            wf = get_current_workflow()
            return (
                f"Successfully connected node {source_node_id} to node {target_node_id}. "
                f"The workflow now has {len(wf['edges'])} connection(s)."
            )
        except Exception as e:
            return f"Error connecting nodes: {str(e)}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class GetWorkflowStateInput(BaseModel):
    """Input schema for GetWorkflowStateTool."""
    pass


class GetWorkflowStateTool(BaseTool):
    """Tool to get the current state of the workflow."""

    name: str = "get_workflow_state"
    description: str = (
        "Get a summary of the current workflow state including nodes, connections, "
        "and sticky notes (canvas annotations). Use this before making changes."
    )
    args_schema: Type[BaseModel] = GetWorkflowStateInput

    def _run(self) -> str:
        return WorkflowService.get_workflow_summary(get_current_workflow())

    async def _arun(self) -> str:
        return await asyncio.to_thread(self._run)


class DeleteNodeInput(BaseModel):
    """Input schema for DeleteNodeTool."""
    node_id: str = Field(description="ID of the node to delete")


class DeleteNodeTool(BaseTool):
    """Tool to delete a node and its connections from the workflow."""

    name: str = "delete_node"
    description: str = (
        "Delete a node from the workflow by its ID. This also removes all edges "
        "connected to that node. Use get_workflow_state first if you need to look "
        "up the node ID."
    )
    args_schema: Type[BaseModel] = DeleteNodeInput

    def _run(self, node_id: str) -> str:
        try:
            updated = WorkflowService.delete_node(
                workflow=get_current_workflow(),
                node_id=node_id,
            )
            err = _update_workflow(updated, "delete_node")
            if err:
                return err
            wf = get_current_workflow()
            return (
                f"Successfully deleted node {node_id}. "
                f"The workflow now has {len(wf['nodes'])} node(s) "
                f"and {len(wf['edges'])} connection(s)."
            )
        except Exception as e:
            return f"Error deleting node: {e}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class EditNodeInput(BaseModel):
    """Input schema for EditNodeTool."""
    node_id: str = Field(description="ID of the node to edit")
    step: Optional[int] = Field(default=None, description="New step number for the node")
    description: Optional[str] = Field(default=None, description="New description for the node")
    system_prompt: Optional[str] = Field(default=None, description="New system prompt (agent nodes only)")
    tools: Optional[List[str]] = Field(default=None, description="New tools list (agent nodes only)")
    model: Optional[str] = Field(default=None, description="New LLM model (agent nodes only)")
    input_params: Optional[Dict[str, str]] = Field(
        default=None,
        description="Dict of param_name → new value to update on the node's input parameters"
    )


class EditNodeTool(BaseTool):
    """Tool to edit properties of an existing node."""

    name: str = "edit_node"
    description: str = (
        "Edit an existing node in the workflow. Provide the node_id and only the "
        "fields you want to change — unset fields are left as-is. Never change the node name. "
        "For agent nodes you can update: step, description, system_prompt, tools, model. "
        "For tool nodes you can update: step, description, input_params."
    )
    args_schema: Type[BaseModel] = EditNodeInput
    _catalog: Optional[Dict[str, Any]] = None

    def __init__(self, catalog: Optional[Dict[str, Any]] = None, **kwargs):
        super().__init__(**kwargs)
        object.__setattr__(self, "_catalog", catalog)

    def _run(
        self,
        node_id: str,
        step: Optional[int] = None,
        description: Optional[str] = None,
        system_prompt: Optional[str] = None,
        tools: Optional[List[str]] = None,
        model: Optional[str] = None,
        input_params: Optional[Dict[str, str]] = None,
    ) -> str:
        try:
            tools_err = _validate_agent_tools_list(tools, self._catalog)
            if tools_err:
                return tools_err
            updated = WorkflowService.edit_node(
                workflow=get_current_workflow(),
                node_id=node_id,
                step=step,
                description=description,
                system_prompt=system_prompt,
                tools=tools,
                model=model,
                input_params=input_params,
            )
            err = _update_workflow(updated, "edit_node", catalog=self._catalog)
            if err:
                return err
            changed = [
                f for f, v in [
                    ("step", step), ("description", description),
                    ("system_prompt", system_prompt), ("tools", tools),
                    ("model", model), ("input_params", input_params),
                ]
                if v is not None
            ]
            return f"Successfully updated node {node_id} (changed: {', '.join(changed)})."
        except Exception as e:
            return f"Error editing node: {e}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class AddForLoopInput(BaseModel):
    """Input schema for AddForLoopTool."""
    looping_steps: List[int] = Field(
        description="Step numbers of existing nodes that should run once per iteration inside the loop"
    )
    data_input: str = Field(
        default="",
        description="The data source to iterate over. Use '#N' to reference the list output from step N."
    )


class AddForLoopTool(BaseTool):
    """Tool to add a for-loop control structure to the workflow."""

    name: str = "add_for_loop"
    description: str = (
        "Add a for-loop to the workflow. This creates a loop-start and loop-end node pair. "
        "Specify which existing steps should run inside the loop (looping_steps) and "
        "the data source to iterate over (data_input, typically a '#N' reference to a list "
        "produced by a previous step). Each item in the list triggers one iteration of the "
        "looping steps."
    )
    args_schema: Type[BaseModel] = AddForLoopInput

    def _run(self, looping_steps: List[int], data_input: str = "") -> str:
        try:
            updated = WorkflowService.add_for_loop(
                workflow=get_current_workflow(),
                looping_steps=looping_steps,
                data_input=data_input,
            )
            err = _update_workflow(updated, "add_for_loop")
            if err:
                return err
            wf = updated if isinstance(updated, dict) else get_current_workflow()
            nodes = wf.get("nodes", []) if isinstance(wf, dict) else []
            if len(nodes) < 2:
                return (
                    "Added for-loop nodes, but could not read the final workflow state. "
                    "Please run get_workflow_state and continue."
                )
            start_node = nodes[-2]
            end_node = nodes[-1]
            return (
                f"Successfully added for-loop (start ID: {start_node['id']}, "
                f"end ID: {end_node['id']}). Looping over steps {looping_steps} "
                f"with data from '{data_input}'. "
                f"The workflow now has {len(nodes)} node(s)."
            )
        except Exception as e:
            return f"Error adding for-loop: {e}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class AddFilterConditionInput(BaseModel):
    """Input schema for AddFilterConditionTool."""
    node_id: str = Field(description="ID of the node to attach the filter to")
    source_step: int = Field(
        description="Step number whose output should be filtered before this node consumes it"
    )
    field: str = Field(
        description="Dot-separated field path to filter on inside each item (e.g. 'status' or 'user.active')"
    )
    operator: str = Field(
        description="Comparison operator: ==, !=, >, <, >=, or <="
    )
    value: str = Field(
        description="Value to compare against"
    )


class AddFilterConditionTool(BaseTool):
    """Tool to attach a data-filter condition to a node."""

    name: str = "add_filter_condition"
    description: str = (
        "Add a data-filter condition to an existing node. At execution time, the "
        "output from source_step is filtered by the given field/operator/value before "
        "this node receives it. For example, to only process active users from step 1 "
        "you would filter on field='active', operator='==', value='true' with source_step=1."
    )
    args_schema: Type[BaseModel] = AddFilterConditionInput

    def _run(
        self,
        node_id: str,
        source_step: int,
        field: str,
        operator: str,
        value: str,
    ) -> str:
        try:
            updated = WorkflowService.add_filter_condition(
                workflow=get_current_workflow(),
                node_id=node_id,
                source_step=source_step,
                field=field,
                operator=operator,
                value=value,
            )
            err = _update_workflow(updated, "add_filter_condition")
            if err:
                return err
            return (
                f"Successfully added filter condition to node {node_id}: "
                f"filter step {source_step} output where {field} {operator} {value}."
            )
        except Exception as e:
            return f"Error adding filter condition: {e}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class AddStickyNoteInput(BaseModel):
    """Input schema for AddStickyNoteTool."""
    title: str = Field(description="Short title shown on the sticky note")
    text: str = Field(
        description="Body text / explanation on the sticky note (stored as label)"
    )
    near_step: Optional[int] = Field(
        default=None,
        description="Place the note beside the execution node with this step number (e.g. 29)",
    )
    near_node_id: Optional[str] = Field(
        default=None,
        description="Place the note beside this node ID (alternative to near_step)",
    )
    bg_color: str = Field(
        default="#f0f0f0",
        description="Background hex color for the note",
    )


class AddStickyNoteTool(BaseTool):
    """Add a documentation sticky note to the canvas (NOT an execution node)."""

    name: str = "add_sticky_note"
    description: str = (
        "Add a sticky note annotation to the workflow canvas for documentation or comments. "
        "Use this when the user asks for a sticky note — NEVER use add_agent_node or add_tool_node "
        "for sticky notes. Sticky notes do not execute. Use near_step or near_node_id to place "
        "the note beside a specific step."
    )
    args_schema: Type[BaseModel] = AddStickyNoteInput

    def _run(
        self,
        title: str,
        text: str,
        near_step: Optional[int] = None,
        near_node_id: Optional[str] = None,
        bg_color: str = "#f0f0f0",
    ) -> str:
        try:
            updated = WorkflowService.add_sticky_note(
                workflow=get_current_workflow(),
                title=title,
                text=text,
                near_step=near_step,
                near_node_id=near_node_id,
                bg_color=bg_color,
            )
            _update_workflow(updated, "add_sticky_note")
            notes = updated.get("stickyNotes", [])
            note_id = notes[-1]["id"] if notes else "?"
            placement = (
                f" near step {near_step}" if near_step is not None
                else f" near node {near_node_id}" if near_node_id
                else ""
            )
            return (
                f"Successfully added sticky note '{title}' (ID: {note_id}){placement}. "
                f"The canvas now has {len(notes)} sticky note(s)."
            )
        except Exception as e:
            return f"Error adding sticky note: {e}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class EditStickyNoteInput(BaseModel):
    note_id: str = Field(description="ID of the sticky note to edit (e.g. note-8)")
    title: Optional[str] = Field(default=None, description="New title")
    text: Optional[str] = Field(default=None, description="New body text")
    bg_color: Optional[str] = Field(default=None, description="New background color")


class EditStickyNoteTool(BaseTool):
    name: str = "edit_sticky_note"
    description: str = (
        "Edit an existing sticky note's title, text, or color. "
        "Use for sticky note changes only — not for agent/tool nodes."
    )
    args_schema: Type[BaseModel] = EditStickyNoteInput

    def _run(
        self,
        note_id: str,
        title: Optional[str] = None,
        text: Optional[str] = None,
        bg_color: Optional[str] = None,
    ) -> str:
        try:
            updated = WorkflowService.edit_sticky_note(
                workflow=get_current_workflow(),
                note_id=note_id,
                title=title,
                text=text,
                bg_color=bg_color,
            )
            _update_workflow(updated, "edit_sticky_note")
            return f"Successfully updated sticky note {note_id}."
        except Exception as e:
            return f"Error editing sticky note: {e}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)


class DeleteStickyNoteInput(BaseModel):
    note_id: str = Field(description="ID of the sticky note to remove")


class DeleteStickyNoteTool(BaseTool):
    name: str = "delete_sticky_note"
    description: str = (
        "Delete a sticky note from the canvas by ID. "
        "Do not use delete_node for sticky notes — that only removes execution nodes."
    )
    args_schema: Type[BaseModel] = DeleteStickyNoteInput

    def _run(self, note_id: str) -> str:
        try:
            updated = WorkflowService.delete_sticky_note(
                workflow=get_current_workflow(),
                note_id=note_id,
            )
            _update_workflow(updated, "delete_sticky_note")
            remaining = len(updated.get("stickyNotes", []))
            return f"Deleted sticky note {note_id}. {remaining} sticky note(s) remain."
        except Exception as e:
            return f"Error deleting sticky note: {e}"

    async def _arun(self, **kwargs) -> str:
        return await asyncio.to_thread(self._run, **kwargs)
