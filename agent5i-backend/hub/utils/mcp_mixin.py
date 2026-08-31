"""
Module Name: mcp_mixin.py
Description: Shared mixin that adds MCP tool support and common async utilities to any agent class.
             Eliminates code duplication across CrawlerAgent, DataAnalyzerAgent, ResearcherAgent,
             ConversationalAgent, VideoAnalyzerAgent, and VisionAgent.

Note: MultiServerMCPClient is stateless by default - each tool invocation creates a fresh
      MCP ClientSession, executes the tool, and cleans up. No explicit close() is needed.
      See: https://docs.langchain.com/oss/python/langchain/mcp
"""

import asyncio
import json
import logging

from hub.utils.token_cost_calculation import compute_cost, compute_cost_async
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_community.callbacks import get_openai_callback
from hub.utils.mcp_loader import (
    DEFAULT_MCP_CONFIG_PATH,
    load_mcp_config,
    load_mcp_tools_filtered,
    mcp_config_for_client,
)

logger = logging.getLogger(__name__)

MCP_CONFIG_PATH = DEFAULT_MCP_CONFIG_PATH


class MCPAgentMixin:
    """
    Mixin that provides MCP tool loading, chat-history parsing, async execution
    helpers, and response extraction to any agent class.

    Usage in __init__:
        self._init_mcp(metadata)          # sets use_mcp_tools / mcp_tools attrs
        ...
        if not self.use_mcp_tools:
            self.agent = create_agent(...)  # build agent immediately
        else:
            self.agent = None               # defer until create()

    Usage with async factory:
        @classmethod
        async def create(cls, metadata):
            inst = cls(metadata)
            await inst._load_mcp_tools(metadata)   # loads & extends self.tools
            inst.agent = create_agent(...)          # now build with all tools
            return inst
    """

    # ------------------------------------------------------------------ #
    #  Initialisation helpers                                              #
    # ------------------------------------------------------------------ #

    def _init_mcp(self, metadata: dict):
        """Initialise MCP-related attributes. Call this early in __init__."""
        from hub.utils.metadata_utils import parse_bool

        self.use_mcp_tools = parse_bool(metadata.get("use_mcp_tools"), default=False)
        self.mcp_tools: list = []
        self._loaded_mcp_server_keys: set[str] = set()

    # ------------------------------------------------------------------ #
    #  MCP tool loading (async)                                            #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _load_mcp_config(config_path: str = MCP_CONFIG_PATH) -> dict:
        """Load MCP server configuration from a JSON file."""
        return load_mcp_config(config_path)

    @staticmethod
    def _normalize_mcp_tool_name(tool) -> str:
        from hub.utils.mcp_loader import normalize_mcp_tool_name

        return normalize_mcp_tool_name(tool)

    @staticmethod
    def _mcp_config_for_mcp_client(mcp_config: dict) -> dict:
        """Drop non-transport keys before passing config to MultiServerMCPClient."""
        return mcp_config_for_client(mcp_config)

    def _append_mcp_system_prompt_hints_from_config(self, mcp_config_with_hints: dict) -> None:
        """Append server-specific MCP prompt hints when matching MCP tools are loaded."""
        if not getattr(self, "use_mcp_tools", False) or not getattr(self, "mcp_tools", None):
            return
        if not hasattr(self, "system_prompt"):
            return

        for server_key, server_cfg in mcp_config_with_hints.items():
            if not isinstance(server_cfg, dict):
                continue

            template = server_cfg.get("system_prompt_hint")
            if not template or not isinstance(template, str):
                continue

            loaded_server_keys = getattr(self, "_loaded_mcp_server_keys", set())
            if loaded_server_keys:
                matched = server_key in loaded_server_keys
            else:
                server_key_lower = server_key.lower()
                matched = any(
                    server_key_lower in self._normalize_mcp_tool_name(tool).lower()
                    for tool in self.mcp_tools
                )
            if not matched:
                continue

            try:
                line = template.format(user_id=getattr(self, "user_id", "")).strip()
            except KeyError as exc:
                logger.warning(
                    "MCP system_prompt_hint for %s missing format key: %s",
                    server_key,
                    exc,
                )
                continue

            if not line or line in self.system_prompt:
                continue

            self.system_prompt += f"\n {line}"
            logger.debug("Appended system_prompt_hint for MCP server %s", server_key)

    async def _load_mcp_tools(self, metadata: dict):
        """
        Load MCP tools and extend *self.tools* in-place.

        Supports filtering via ``metadata["mcp_tools"]``:
        * MCP server names  -> all tools from those servers
        * Individual tool names -> only those tools (resolved via mcp_config.json)
        * Mix of both
        * Empty / absent     -> all tools from every configured server
        """
        mcp_config_raw = self._load_mcp_config()
        if not mcp_config_for_client(mcp_config_raw):
            logger.info("No MCP configuration found. Skipping MCP tool loading.")
            return

        try:
            requested_items = metadata.get("mcp_tools", [])
            self.mcp_tools, self._loaded_mcp_server_keys = await load_mcp_tools_filtered(
                mcp_config_raw,
                requested_items,
            )

            self.tools.extend(self.mcp_tools)
            self._append_mcp_system_prompt_hints_from_config(mcp_config_raw)
            logger.info(
                "MCP tools loaded: %d MCP, %d total",
                len(self.mcp_tools),
                len(self.tools),
            )

        except Exception as e:
            logger.error("Failed to load MCP tools: %s", e)
            self.mcp_tools = []

    # ------------------------------------------------------------------ #
    #  Chat-history parsing                                                #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _parse_chat_history(history: list) -> list:
        """
        Convert a heterogeneous chat-history list (tuples, dicts, BaseMessages)
        into a uniform list of LangChain BaseMessage objects.
        """
        messages = []
        for msg in history:
            if isinstance(msg, BaseMessage):
                messages.append(msg)
            elif isinstance(msg, tuple) and len(msg) == 2:
                role, content = msg
                if role.lower() in ("user", "human"):
                    messages.append(HumanMessage(content=content))
                elif role.lower() in ("assistant", "ai"):
                    messages.append(AIMessage(content=content))
            elif isinstance(msg, dict):
                role = msg.get("type", "")
                content = msg.get("content", "")
                if role.lower() in ("user", "human"):
                    messages.append(HumanMessage(content=content))
                elif role.lower() in ("assistant", "ai"):
                    messages.append(AIMessage(content=content))
        return messages

    # ------------------------------------------------------------------ #
    #  Response / metadata extraction                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _extract_output(response: dict) -> str:
        """
        Pull the final text from an agent response dict.
        
        Handles various edge cases:
        - AIMessage with tool calls (content may be empty)
        - Content as a list (newer OpenAI format)
        - Empty content after tool execution
        """
        result_messages = response.get("messages", [])
        if not result_messages:
            logger.warning("[_extract_output] No messages in response")
            return "No response generated."
        
        logger.debug(f"[_extract_output] Processing {len(result_messages)} messages")
        
        # Iterate from the end to find the last meaningful content
        for i, msg in enumerate(reversed(result_messages)):
            msg_type = type(msg).__name__
            content = getattr(msg, "content", None)
            tool_calls = getattr(msg, "tool_calls", None)
            
            logger.debug(f"[_extract_output] Message {len(result_messages) - i}: type={msg_type}, "
                        f"content_type={type(content).__name__}, has_tool_calls={bool(tool_calls)}")
            
            # Handle list content (newer OpenAI format)
            if isinstance(content, list):
                # Extract text from content blocks
                text_parts = []
                for item in content:
                    if isinstance(item, str):
                        text_parts.append(item)
                    elif isinstance(item, dict) and item.get("type") == "text":
                        text_parts.append(item.get("text", ""))
                content = " ".join(text_parts).strip()
                logger.debug(f"[_extract_output] Extracted from list: '{content[:100]}...' " if len(str(content)) > 100 else f"[_extract_output] Extracted from list: '{content}'")
            
            # Return if we have meaningful content
            if content and str(content).strip():
                return str(content)
            
            # Check for tool calls info if content is empty
            if tool_calls:
                logger.debug(f"[_extract_output] Message has {len(tool_calls)} tool calls but no content, checking earlier messages")
                continue
        
        # Fallback: return the last message as string
        logger.warning("[_extract_output] No meaningful content found in any message, using fallback")
        final = result_messages[-1]
        content = getattr(final, "content", None)
        if content:
            return str(content)
        return "No response generated."

    @staticmethod
    def _build_meta_info(cb, model_name) -> dict:
        """Build meta-info from callback (sync). Prefer _build_meta_info_async from async execute()."""
        total_cost = cb.total_cost
        if total_cost is None or total_cost == 0.0:
            total_cost = compute_cost(model_name, cb.prompt_tokens, cb.completion_tokens)
        return {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": total_cost,
        }

    @staticmethod
    async def _build_meta_info_async(cb, model_name) -> dict:
        """Like _build_meta_info but DB-backed cost lookup is async-safe."""
        total_cost = cb.total_cost
        if total_cost is None or total_cost == 0.0:
            total_cost = await compute_cost_async(
                model_name, cb.prompt_tokens, cb.completion_tokens
            )
        return {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": total_cost,
        }

    # ------------------------------------------------------------------ #
    #  Sync-to-async bridge                                                #
    # ------------------------------------------------------------------ #

    def _library_agent_name(self) -> str:
        return self.__class__.__name__

    def _format_stream_input(self, input: str, metadata: dict) -> str:
        """Override in subclasses to mirror execute() input shaping (urls, topic, etc.)."""
        return input

    def _build_current_input_message(self, input: str, metadata: dict):
        input_text = self._format_stream_input(input, metadata)
        return HumanMessage(content=f"[CURRENT USER INPUT]: {input_text}")

    async def _build_stream_messages(self, memory, input: str, metadata: dict) -> list:
        from hub.core.memoryservice.chat_memory_service import build_messages_from_memory

        messages = build_messages_from_memory(memory, getattr(self, "memories", None))
        messages.append(self._build_current_input_message(input, metadata))
        return messages

    async def execute_stream(self, input: str, metadata: dict | None = None):
        """Stream token chunks from create_agent graphs, then emit a done event."""
        import uuid

        from langfuse import propagate_attributes
        from langfuse_client import langfuse
        from hub.utils.message_content import stream_chunk_text
        from hub.core.memoryservice.chat_memory_service import (
            extract_tools_and_update_memories,
            get_chat_memory,
            save_chat,
        )

        metadata = metadata or {}
        agent_name = self._library_agent_name()
        tab_id = metadata.get("session_id") or str(uuid.uuid4())
        memory = await get_chat_memory(self.user_id, tab_id, agent_name)
        messages = await self._build_stream_messages(memory, input, metadata)
        username = metadata.get("username", "Anonymous")
        file_path = metadata.get("file_path")
        full_response = ""
        last_state = None

        with get_openai_callback() as cb:
            try:
                with langfuse.start_as_current_observation(as_type="span", name=agent_name) as root_span:
                    with propagate_attributes(
                        session_id=tab_id,
                        user_id=username,
                        metadata={"agent": agent_name, "user": username},
                    ):
                        async for event in self.agent.astream_events(
                            {"messages": messages},
                            version="v2",
                            config={"callbacks": [self.langfuse_handler]},
                        ):
                            if event["event"] == "on_chat_model_stream":
                                chunk = event["data"]["chunk"]
                                text = stream_chunk_text(chunk)
                                if text:
                                    full_response += text
                                    yield {"type": "chunk", "content": text}
                            elif event["event"] == "on_chain_end":
                                output = event["data"].get("output")
                                if isinstance(output, dict) and "messages" in output:
                                    last_state = output

                        if last_state:
                            output = self._extract_output(last_state)
                        else:
                            output = full_response or "No response generated."
                        root_span.update(
                            input={"query": input},
                            output={"response": output},
                        )
            except Exception as exc:
                logger.error("execute_stream error for %s: %s", agent_name, exc)
                yield {"type": "error", "message": str(exc)}
                return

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
            last_state or {"messages": []}, self.user_id, agent_name
        )
        metainfo = await self._build_meta_info_async(cb, self.model_name)
        done = {
            "type": "done",
            "session_id": tab_id,
            "message": output,
            "metainfo": metainfo,
        }
        if updated_memories is not None:
            done["memories"] = updated_memories
        yield done

    @staticmethod
    def _run_async(coro):
        """
        Run an awaitable from a synchronous context.
        Handles the common cases: no loop, running loop (with nest_asyncio
        fallback), or brand-new loop.
        """
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                try:
                    import nest_asyncio
                    nest_asyncio.apply()
                    return loop.run_until_complete(coro)
                except ImportError:
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as pool:
                        return pool.submit(asyncio.run, coro).result()
            return loop.run_until_complete(coro)
        except RuntimeError:
            return asyncio.run(coro)
