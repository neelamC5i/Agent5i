from langchain_core.tools import tool
from typing import Type
from pydantic import BaseModel, create_model, Field
from langchain.tools import Tool
from langchain.tools import StructuredTool


def create_nested_input_model(metadata: dict):
    inner_fields = {
        name: (meta["type"], Field(..., description=meta.get("description", "")))
        for name, meta in metadata.items()
    }

    InnerModel = create_model("InnerModel", **inner_fields)

    class InputModel(BaseModel):
        inputs: InnerModel

    return InputModel, InnerModel


def agent_to_tool(agent_class: Type, metadata: dict, name: str = None, description: str = None) -> StructuredTool:
    """
    Convert an agent class into a LangChain StructuredTool.
    The agent takes a single input: `inputs` (dict), whose structure is defined by metadata.
    """
    InputModel, _ = create_nested_input_model(metadata)

    def _run_tool(inputs):
        agent = agent_class(inputs.dict())
        return agent.execute(inputs.dict())

    return StructuredTool(
        name=name or agent_class.__name__,
        description=description or f"Tool wrapping {agent_class.__name__}",
        func=_run_tool,
        args_schema=InputModel
    )
