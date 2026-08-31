from hub.main import main, stream_main
from hub.schemas.agents_schemas import BaseInput
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition, StructuredInputDefinition, PromptAgentDefinitionTextOptions, TextResponseFormatJsonSchema
from azure.identity import ClientSecretCredential
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.prompts import ChatPromptTemplate
from pydantic.v1 import BaseModel, Field
from typing import List
from .models import Agent, Tool
from .serializers import AgentSerializer
from tools.serializers import ToolSerializer

from utils.common import generate_signed_url

from hub.core.llm.base import get_llm_instance
from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

PROMPT = """
Provided is the below information about a tool and agent.

######### tool info #########: 
{tool}

######### agent info #########:
{agent}


Based on the below given query, identify tools and agents requird to perform the task mention in the query

query: 
{query}
"""


ALLOWED_MIME_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpeg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/svg+xml": "svg"
}


class NewTool(BaseModel):
    tool_name: str = Field(..., description="Tool Name")
    tool_category: str = Field(..., description="Tool Category")


class ToolList(BaseModel):
    task: List[NewTool]


def execute_agent(name, user_input, metadata):
    input_payload = BaseInput(
        sender="1f23a2b7-97e3-4cfe-b6e0-1f0af3ca2d51",
        type="agents",
        name=name,
        user_input=user_input,
        metadata=metadata
    )

    result = main(input_payload)
    return result


async def stream_agent(name: str, user_input: str, metadata: dict):
    """Async generator that streams agent response chunks via SSE."""
    input_payload = BaseInput(
        sender="1f23a2b7-97e3-4cfe-b6e0-1f0af3ca2d51",
        type="agents",
        name=name,
        user_input=user_input,
        metadata=metadata
    )
    async for chunk in stream_main(input_payload):
        yield chunk


def generate_recipe(user_input, agent_info, tool_info):
    llm = get_llm_instance(LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

    chain = ChatPromptTemplate.from_template(PROMPT) | llm.with_structured_output(ToolList)
    output_task_list = chain.invoke({"tool": tool_info,
                                    "agent": agent_info,
                                     "query": user_input})

    try:
        results_to_return = []
        for num, task in enumerate(output_task_list.task):

            if "Agent" in task.tool_name:
                search_term = task.tool_name
                agent = Agent.objects.get(name__icontains=search_term)
                data = AgentSerializer(agent).data
                data["type"] = "agents"
                data["step"] = num + 1
                data["rules"] = []
                data["outputType"] = []
                data["image_url"] = generate_signed_url("static", f'{task.tool_name}.png')

            elif "Tool" in task.tool_name:
                search_term = task.tool_name
                tool = Tool.objects.get(name__icontains=search_term)
                data = ToolSerializer(tool).data
                data["type"] = "tools"
                data["step"] = num + 1
                data["rules"] = []
                data["outputType"] = []
                data["image_url"] = generate_signed_url("static", f'{task.tool_name}.png')

            else:
                print("something wrong")
                continue

            op_struct = {
                "id": str(num + 1),
                "data": data,
                "type": "custom",
                "position": {
                        "x": (num + 1) * 70,
                        "y": (num + 1) * 100
                },
            }
            results_to_return.append(op_struct)

        edges = []
        for index in range(len(results_to_return) - 1):
            source_id = results_to_return[index]["id"]
            target_id = results_to_return[index + 1]["id"]
            edges.append({
                "id": f"xy-edge__{source_id}a-{target_id}b",
                "type": "custom-edge",
                "source": source_id,
                "target": target_id,
                "sourceHandle": "a",
                "targetHandle": "b",
                "animated": True,
                "selected": False,
            })

    except Exception as e:
        print(f"An error occurred: {e}")
        return {"nodes": [], "edges": []}

    return {"nodes": results_to_return, "edges": edges}

### Helpers for export to azure agents
def _build_credential(credentials: dict):
    return ClientSecretCredential(
        tenant_id=credentials["tenant_id"],
        client_id=credentials["client_id"],
        client_secret=credentials["client_secret"],
    )

def get_project_client(credentials: dict) -> AIProjectClient:
    return AIProjectClient(
        endpoint=credentials["endpoint"],
        credential=_build_credential(credentials),
    )

def get_deployed_model_names(credentials: dict) -> list[str]:
    """
    Fetches all model deployment names from the user's Foundry project.
    Returns a list of deployment name strings, e.g. ["gpt-4o-mini", "gpt-4o"].
    """
    try:
        project_client = get_project_client(credentials)
        deployments = project_client.deployments.list()  # returns an iterable
        return [d.name for d in deployments]
    except Exception as e:
        # If we can't fetch deployments, we skip the check rather than blocking export
        raise Exception(f"Failed to fetch deployments from Foundry project: {e}") from e

def check_model_compatibility(agent_model: str, deployed_models: list[str]) -> dict:
    """
    Compares agent's model against deployed models in the user's Foundry project.

    Returns:
        {
            "compatible": True/False,
            "warning": None or str,
            "resolved_model": str   # the model name to actually use
        }
    """
    if agent_model in deployed_models:
        return {
            "compatible": True,
            "warning": None,
            "resolved_model": agent_model,
        }

    # Build a helpful warning listing what IS available
    available = ", ".join(deployed_models) if deployed_models else "none found"

    return {
        "compatible": False,
        "warning": (
            f"Model '{agent_model}' is not deployed in your Azure Foundry project. "
            f"Available deployments: [{available}]. "
            f"Exporting anyway using '{agent_model}' — Azure will reject the request "
            f"if this deployment does not exist."
        ),
        "resolved_model": agent_model,  # still use it, let Azure surface the error if needed
    }

def build_instructions(agent) -> str:
    """
    Merges agent.system_prompt, input_params, output_params, and rules
    into a single structured system prompt for Azure Foundry.

    Handles missing fields gracefully — only sections with actual data
    are included in the output.
    """
    sections = []

    # 1. Core system prompt
    if agent.system_prompt:
        sections.append(agent.system_prompt.strip())

    # 2. Rules
    # Expects agent.rules as a list of dicts, e.g.:
    # [{"rulename": "Never Return Empty", "ruleDescription": "..."}]
    if hasattr(agent, "rules") and agent.rules:
        lines = ["---", "## Rules", ""]
        for i, rule in enumerate(agent.rules, 1):
            name = rule.get("rulename") or rule.get("name", f"Rule {i}")
            desc = rule.get("ruleDescription") or rule.get("description", "")
            lines.append(f"{i}. **{name}**: {desc}")
        sections.append("\n".join(lines))

    return "\n\n".join(sections)

OUTPUT_KEY_TYPE_MAP = {
    "str":   "string",
    "int":   "integer",
    "float": "number",
    "bool":  "boolean",
    "list":  "array",
    "dict":  "object",
    "any":   "string",
}

INPUT_FIELD_TYPE_MAP = {
    "text":     "string",
    "textarea": "string",
    "number":   "number",
    "dropdown": "string",
    "boolean":  "boolean",
}

def build_structured_inputs(input_params: list) -> dict | None:
    """
    Converts input_params (excluding 'model') into a dict of
    StructuredInputDefinition objects for PromptAgentDefinition.structured_inputs.

    Your input_params shape:
    [
        {"name": "data",     "title": "data",     "field_type": "text", ...},
        {"name": "database", "title": "database", "field_type": "text", ...},
    ]

    Returns None if no valid params found.
    """
    if not input_params:
        return None

    structured = {}

    for param in input_params:
        name = param.get("name")
        if not name or name == "model":   # skip model field
            continue

        field_type  = param.get("field_type", "text")
        description = param.get("description") or param.get("title") or name
        placeholder = param.get("placeholder", "")

        structured[name] = StructuredInputDefinition(
            description=description or placeholder or name,
            required=True,   # treat all non-model inputs as required
        )

    return structured if structured else None


def build_text_options(output_params: list, agent_name: str) -> PromptAgentDefinitionTextOptions | None:
    """
    Converts output_params into a PromptAgentDefinitionTextOptions with a
    ResponseFormatJsonSchema — enforcing structured JSON output on the agent.

    Your output_params shape:
    [
        {"outputKey": "warehouse_id",  "outputKeyType": "str", "outputDescription": ""},
        {"outputKey": "primary_root_cause", "outputKeyType": "str", "outputDescription": "..."},
    ]

    Returns None if no valid params found.
    """
    if not output_params:
        return None

    properties = {}
    required   = []

    for param in output_params:
        key  = param.get("outputKey")
        typ  = param.get("outputKeyType", "str")
        desc = param.get("outputDescription", "")

        if not key:
            continue

        json_type = OUTPUT_KEY_TYPE_MAP.get(typ, "string")
        prop = {"type": json_type}
        if desc:
            prop["description"] = desc
        if json_type == "array":
            prop["items"] = {}
        if json_type == "object":
            prop["additionalProperties"] = {}

        properties[key] = prop
        required.append(key)

    if not properties:
        return None

    schema_name = (
        agent_name.lower()
        .replace(" ", "_")
        .replace("-", "_")
        + "_output"
    )

    return PromptAgentDefinitionTextOptions(
        format=TextResponseFormatJsonSchema(
            name=schema_name,
            schema={
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
            strict=True,
        )
    )

def export_agent(agent, credentials: dict) -> dict:
    # 1. Model compatibility check — unchanged
    try:
        deployed_models = get_deployed_model_names(credentials)
    except Exception as e:
        deployed_models = []
        fetch_warning = str(e)
    else:
        fetch_warning = None

    agent_model = credentials.get("model_deployment") or agent.model
    check = check_model_compatibility(agent_model, deployed_models)

    warning = None
    if fetch_warning:
        warning = f"Could not verify deployed models: {fetch_warning}"
    elif not check["compatible"]:
        warning = check["warning"]

    # 2. Build input/output mappings
    input_params  = [p for p in (agent.input_params or []) if p.get("name") != "model"]
    output_params = agent.output_params or []

    structured_inputs = build_structured_inputs(input_params)
    text_options      = build_text_options(output_params, agent.name)

    # 3. Build definition kwargs — only include fields that have values
    definition_kwargs = dict(
        model=check["resolved_model"],
        instructions=build_instructions(agent),
    )
    if structured_inputs:
        definition_kwargs["structured_inputs"] = structured_inputs
    if text_options:
        definition_kwargs["text"] = text_options

    # 4. Create the agent
    project_client = get_project_client(credentials)

    try:
        azure_agent = project_client.agents.create_version(
            agent_name=agent.name.replace(" ", "-").lower(),
            definition=PromptAgentDefinition(**definition_kwargs),
        )
    except Exception as e:
        # If structured output fails, retry without text_options and warn
        if text_options is not None and (
            "text" in str(e).lower() or "format" in str(e).lower()
        ):
            try:
                definition_kwargs.pop("text", None)
                azure_agent = project_client.agents.create_version(
                    agent_name=agent.name.replace(" ", "-").lower(),
                    definition=PromptAgentDefinition(**definition_kwargs),
                )
                warning = (warning or "") + (
                    " Structured output (text/response_format) was not applied — "
                    f"model '{check['resolved_model']}' may not support it."
                )
            except Exception as e2:
                raise Exception(f"Azure Foundry rejected the request: {e2}") from e2
        else:
            raise Exception(f"Azure Foundry rejected the request: {e}") from e

    return {
        "azure_agent_id": azure_agent.id,
        "azure_agent_version": azure_agent.version,
        "model": check["resolved_model"],
        "warning": warning,
    }