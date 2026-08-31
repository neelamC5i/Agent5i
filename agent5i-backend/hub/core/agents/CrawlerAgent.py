"""
Module Name: CrawlerAgent.py
Description: This module contains the CrawlerAgent class, which is responsible for crawling data from links provided to it.
"""

import copy, uuid

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage,SystemMessage
from langchain_community.callbacks import get_openai_callback
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from langfuse_client import langfuse
from hub.config import LLM_METHOD, LLM_CONFIG
from hub.core.prompt_hub.CrawlerAgent import SYSTEM_PROMPT
from hub.core.agenttools.CrawlTool import CrawlTool
from hub.core.agenttools.SendEmailTool import SendEmailTool
from hub.core.agenttools.AgentMultitool import AgentMultitool
from hub.core.agenttools.UserMultitool import UserMultitool
from hub.core.llm.base import get_llm_instance
from hub.utils.mcp_mixin import MCPAgentMixin
from hub.core.memoryservice.chat_memory_service import (
    get_chat_memory,
    save_chat,
    build_messages_from_memory,
    extract_tools_and_update_memories
)


class CrawlerAgent(MCPAgentMixin):
    """
    Class for the Crawler agent.
    """

    def __init__(self, metadata={}):
        self._init_mcp(metadata)

        # Handle model as either a dict (from workflow) or string (direct call)
        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o-mini")
        else:
            self.model_name = metadata.get("model", "gpt-4o-mini")

        self.user_id = metadata.get("user_id", "")
        self.temperature = metadata.get("temperature", 0)
        self.memories = metadata.get("memories", None)
        self.system_prompt = SYSTEM_PROMPT

        # Create a thread-safe copy of config to avoid race conditions
        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config['deployment_name'] = self.model_name
        llm_config['model_name'] = self.model_name
        llm_config['llm_kwargs']['temperature'] = self.temperature
        self.tools = [CrawlTool(),
                      SendEmailTool(),
                      AgentMultitool(user_id=str(self.user_id), agentname="CrawlerAgent"),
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
        urls = metadata.get("urls")
        if urls:
            return f"{input}\n\nURLs to process: {urls}"
        return input

    def execute_sync(self, input, metadata={}):
        """Synchronous wrapper for backward compatibility."""
        return self._run_async(self.execute(input, metadata))

    async def execute(self, input, metadata={}):
        agent_name = "CrawlerAgent"
        tab_id = metadata.get("session_id") or str(uuid.uuid4())
        memory = await get_chat_memory(self.user_id, tab_id,agent_name)
        messages = build_messages_from_memory(memory, self.memories)
        urls = metadata.get("urls", None)
        input_text = f"{input}\n\nURLs to process: {urls}" if urls else input
        messages.append(HumanMessage(content=f"[CURRENT USER INPUT]: {input_text}"))
        session_id = tab_id
        with langfuse.start_as_current_observation(as_type="span", name="CrawlerAgent") as root_span:
            with propagate_attributes(
                session_id=session_id,
                user_id=metadata.get("username", "Anonymous"),
                metadata={"agent": "CrawlerAgent", "user": metadata.get("username", "Anonymous")},
            ):
                with get_openai_callback() as cb:
                    response = await self.agent.ainvoke(
                        {"messages": messages},
                        config={"callbacks": [self.langfuse_handler]},
                    )
                    output = self._extract_output(response)
                    root_span.update(
                        input={"query": input, "urls": urls},
                        output={"response": output},
                    )

        langfuse.flush()
        await save_chat(
        self,
        user_id=self.user_id,
        tab_id=tab_id,
        agent_name=agent_name,
        user_msg=input,
        ai_msg=output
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
