"""
Module Name: VideoAnalyzerAgent.py
Description: This module contains the VideoAnalyzerAgent class, which has the capability to understand videos.
"""

import uuid

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_community.callbacks import get_openai_callback
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler
from langfuse.media import LangfuseMedia

from langfuse_client import langfuse

from hub.config import LLM_METHOD, VISION_CONFIG
from hub.core.prompt_hub.VideoAnalyzerAgent import SYSTEM_PROMPT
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


class VideoAnalyzerAgent(MCPAgentMixin):
    """
    Class for the VideoAnalyzerAgent.
    """

    def __init__(self, metadata={}):
        self._init_mcp(metadata)

        self.user_id = metadata.get("user_id", "")
        self.tools = [get_summary,
                      AgentMultitool(user_id=str(self.user_id), agentname="VideoAnalyzerAgent"),
                      UserMultitool(user_id=str(self.user_id), agentname=None)]
        self.memories = metadata.get("memories", None)
        self.system_prompt = SYSTEM_PROMPT
         
        self.langfuse_handler = CallbackHandler()

        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **VISION_CONFIG[LLM_METHOD])
        if self.llm is None:
            raise ValueError(
                "Failed to initialize LLM for VideoAnalyzerAgent. "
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

    def _format_stream_input(self, input, metadata={}):
        video_path = metadata.get("file_path")
        if video_path:
            return f"Video path: {video_path}\n\n{input}"
        return input

    def execute_sync(self, input, metadata={}):
        """Synchronous wrapper for backward compatibility."""
        return self._run_async(self.execute(input, metadata))

    async def execute(self, input, metadata={}):
        agent_name = "VideoAnalyzerAgent" 
        video_path = metadata.get("file_path", None)
        tab_id = metadata.get("session_id") or str(uuid.uuid4())
        memory = await get_chat_memory(self.user_id, tab_id,agent_name)
        messages = build_messages_from_memory(memory, self.memories)
        input_text = f"Video path: {video_path}\n\n{input}" if video_path else input
        messages.append(HumanMessage(content=f"[CURRENT USER INPUT]: {input_text}"))
        session_id = tab_id  
        video_media = None
        if video_path:
            with open(video_path, "rb") as video_file:
                video_bytes = video_file.read()
            video_media = LangfuseMedia(content_bytes=video_bytes, content_type="video/mp4")
        
        with langfuse.start_as_current_observation(as_type="span", name="VideoAnalyzerAgent") as root_span:
            with propagate_attributes(
                session_id=session_id,
                user_id=metadata.get("username", "Anonymous"),
                metadata={"agent": "VideoAnalyzerAgent", "user": metadata.get("username", "Anonymous")},
            ):
                with get_openai_callback() as cb:
                    response = await self.agent.ainvoke(
                        {"messages": messages},
                        config={"callbacks": [self.langfuse_handler]},
                    )
                    output = self._extract_output(response)
                    root_span.update(
                        input={"query": input, "file_path": video_path},
                        metadata={
                            "video": video_media,
                            "video_size": len(video_bytes) if video_path else 0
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
        file_path=video_path,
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
