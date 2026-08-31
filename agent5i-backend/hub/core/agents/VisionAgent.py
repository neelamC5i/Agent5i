"""
Module Name: VisionAgent.py
Description: This module contains the VisionAgent class, which has the capability to understand images.
"""

import base64, copy, uuid

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_community.callbacks import get_openai_callback
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from langfuse_client import langfuse

from hub.config import LLM_METHOD, VISION_CONFIG
from hub.core.prompt_hub.VisionAgent import SYSTEM_PROMPT
from hub.core.agenttools.GeminiSummaryTool import get_summary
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


class VisionAgent(MCPAgentMixin):
    """
    Class for the Vision agent.
    """

    def __init__(self, metadata={}):
        self._init_mcp(metadata)

        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o")
        else:
            self.model_name = metadata.get("model", "gpt-4o")

        self.user_id = metadata.get("user_id", "")
        self.tools = [get_summary,
                      AgentMultitool(user_id=str(self.user_id), agentname="VisionAgent"),
                      UserMultitool(user_id=str(self.user_id), agentname=None)]
        self.memories = metadata.get("memories", None)
        self.system_prompt = SYSTEM_PROMPT
        
        self.langfuse_handler = CallbackHandler()

        llm_config = copy.deepcopy(VISION_CONFIG[LLM_METHOD])
        llm_config["model_name"] = self.model_name

        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)
        if self.llm is None:
            raise ValueError(
                "Failed to initialize LLM for VisionAgent. "
                "get_llm_instance returned None."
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
        )

    @classmethod
    async def create(cls, metadata: dict):
        """Async factory – required when MCP tools are enabled."""
        inst = cls(metadata)
        if inst.use_mcp_tools:
            await inst._load_mcp_tools(metadata)
        if inst.agent is None:
            inst._build_agent()
        return inst

    @staticmethod
    def encode_image(image_path):
        """Encode an image into a base64 string."""
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    def _build_current_input_message(self, input, metadata={}):
        image_path = metadata.get("file_path")
        if image_path:
            image_data = self.encode_image(image_path)
            return HumanMessage(
                content=[
                    {"type": "text", "text": f"[CURRENT USER INPUT]: {input}"},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image_data}"},
                    },
                ]
            )
        return super()._build_current_input_message(input, metadata)

    def execute_sync(self, input, metadata={}):
        """Synchronous wrapper for backward compatibility."""
        return self._run_async(self.execute(input, metadata))

    async def execute(self, input, metadata={}):
        agent_name = "VisionAgent"
        image_path = metadata.get("file_path", None)
        tab_id = metadata.get("session_id") or str(uuid.uuid4())
        memory = await get_chat_memory(self.user_id, tab_id,agent_name)
        messages = build_messages_from_memory(memory, self.memories)

        # Build multimodal message if image is provided
        if image_path:
            image_data = self.encode_image(image_path)
            input_message = HumanMessage(
                content=[
                    {"type": "text", "text": f"[CURRENT USER INPUT]: {input}"},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image_data}"},
                    },
                ]
            )
        else:
            input_message = HumanMessage(content=f"[CURRENT USER INPUT]: {input}")

        messages.append(input_message)

        session_id = tab_id
        with langfuse.start_as_current_observation(as_type="span", name="VisionAgent") as root_span:
            with propagate_attributes(
                session_id=session_id,
                user_id=metadata.get("username", "Anonymous"),
                metadata={"agent": "VisionAgent", "user": metadata.get("username", "Anonymous")},
            ):
                with get_openai_callback() as cb:
                    response = await self.agent.ainvoke(
                        {"messages": messages},
                        config={"callbacks": [self.langfuse_handler]},
                    )
                    output = self._extract_output(response)
                    root_span.update(
                        input={
                            "query": input,
                            "has_image": bool(image_path),
                            "file_path": image_path,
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
            file_path=image_path,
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
