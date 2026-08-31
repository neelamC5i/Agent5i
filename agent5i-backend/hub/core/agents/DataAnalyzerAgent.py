"""
Module Name: DataAnalyzerAgent.py
Description: This module contains the DataAnalyzerAgent class, which can analyze the data and generate insights.
"""

import copy, uuid

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_community.callbacks import get_openai_callback
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from langfuse_client import langfuse
from langfuse.media import LangfuseMedia
from hub.config import LLM_METHOD, LLM_CONFIG
from hub.core.prompt_hub.DataAnalyzerAgent import SYSTEM_PROMPT
from hub.core.llm.base import get_llm_instance
from hub.utils.mcp_mixin import MCPAgentMixin
from hub.core.agenttools.AgentMultitool import AgentMultitool
from hub.core.agenttools.UserMultitool import UserMultitool
from hub.core.memoryservice.chat_memory_service import (
    get_chat_memory,
    save_chat,
    build_messages_from_memory,
    extract_tools_and_update_memories
)


class DataAnalyzerAgent(MCPAgentMixin):
    """
    Class for the DataAnalyzerAgent agent.
    """

    def __init__(self, metadata={}):
        # Set default use_mcp_tools to True if not explicitly provided
        if "use_mcp_tools" not in metadata:
            metadata["use_mcp_tools"] = True
        
        # Set default MCP tools for DataAnalyzerAgent if use_mcp_tools is enabled
        # but no specific mcp_tools are provided
        if metadata.get("use_mcp_tools", False) and not metadata.get("mcp_tools"):
            metadata["mcp_tools"] = ["data_transformation_mcp", "file_ops_mcp"]
        
        self._init_mcp(metadata)

        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o-mini")
        else:
            self.model_name = metadata.get("model", "gpt-4o-mini")

        self.temperature = metadata.get("temperature", 0)
        self.user_id = metadata.get("user_id", "")
        self.memories = metadata.get("memories", None)
        self.system_prompt = SYSTEM_PROMPT

        # Create a thread-safe copy of config to avoid race conditions
        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config['deployment_name'] = self.model_name
        llm_config['model_name'] = self.model_name
        llm_config['llm_kwargs']['temperature'] = self.temperature

        self.tools = [AgentMultitool(user_id=str(self.user_id), agentname="DataAnalyzerAgent"),
                      UserMultitool(user_id=str(self.user_id), agentname=None)]
       
        self.langfuse_handler = CallbackHandler()

        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)
        if self.llm is None:
            raise ValueError(
                f"Failed to initialize LLM for model '{self.model_name}'. "
                f"get_llm_instance returned None."
            )

        if not self.use_mcp_tools:
            self._build_agent()
        else:
            self.agent = None

    def _build_agent(self):
        self.agent = create_agent(
            model=self.llm,
            tools=self.tools,
            system_prompt=self.system_prompt
        ).with_config({"recursion_limit": 10})

    @classmethod
    async def create(cls, metadata: dict):
        """Async factory – required when MCP tools are enabled."""
        inst = cls(metadata)
        if inst.use_mcp_tools:
            await inst._load_mcp_tools(metadata)
        if inst.agent is None:
            inst._build_agent()
        return inst

    def _format_stream_input(self, input, metadata={}):
        file_path = metadata.get("file_path")
        if file_path:
            return f"File path: {file_path}\n\n{input}"
        return input

    def execute_sync(self, input, metadata={}):
        """Synchronous wrapper for backward compatibility."""
        return self._run_async(self.execute(input, metadata))

    async def execute(self, input, metadata={}):
        agent_name = "DataAnalyzerAgent"
        file_path = metadata.get("file_path", None)

        tab_id = metadata.get("session_id") or str(uuid.uuid4())
        memory = await get_chat_memory(self.user_id, tab_id,agent_name)
        messages = build_messages_from_memory(memory, self.memories)
        input_text = f"File path: {file_path}\n\n{input}" if file_path else input
        messages.append(HumanMessage(content=f"[CURRENT USER INPUT]: {input_text}"))
        session_id = tab_id
        file_media=None
        if file_path:
            with open(file_path, "rb") as f:
                file_bytes = f.read()
            file_media = LangfuseMedia(content_bytes=file_bytes, content_type="text/csv")
        
        with langfuse.start_as_current_observation(as_type="span", name="DataAnalyzerAgent") as root_span:
            with propagate_attributes(
                session_id=session_id,
                user_id=metadata.get("username", "Anonymous"),
                metadata={"agent": "DataAnalyzerAgent", "user": metadata.get("username", "Anonymous")},
            ):
                with get_openai_callback() as cb:
                    response = await self.agent.ainvoke(
                        {"messages": messages},
                        config={"callbacks": [self.langfuse_handler]},
                    )
                    output = self._extract_output(response)
                    root_span.update(
                        input={"query": input, "file_path": file_path},
                        metadata={
                            "file": file_media,
                            "file_size": len(file_bytes) if file_path else 0
                        },
                        output={"response": output},
                    )

        langfuse.flush()
        await save_chat(
        self,
        user_id=self.user_id,
        tab_id=tab_id,
        agent_name=agent_name,
        user_msg=input,
        ai_msg=output,
        file_path=file_path,
        )

        updated_memories = await extract_tools_and_update_memories(
            response, self.user_id, agent_name
        )
        result = {
            "success": True,
            "message": output,
            "metainfo": await self._build_meta_info_async(cb, self.model_name),
            "session_id": session_id
        }
        
        if updated_memories is not None:
            result["memories"] = updated_memories
        
        return result
