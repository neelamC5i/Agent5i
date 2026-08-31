"""
PlatformChatAgent — platform-wide assistant using langchain.agents.create_agent.
"""

import copy
import json
import logging
import asyncio
import threading
from contextlib import nullcontext
from typing import Any, AsyncGenerator, Optional

from langchain.agents import create_agent
from langchain_community.callbacks import get_openai_callback
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langfuse import propagate_attributes
from langfuse.langchain import CallbackHandler

from hub.config import LLM_CONFIG, LLM_METHOD
from hub.core.llm.base import get_llm_instance
from hub.core.memoryservice.chat_memory_service import (
    build_messages_from_memory,
    get_chat_memory,
    save_chat_to_db,
    summarize_messages,
)
from langfuse_client import langfuse
from platform_chat.context import page_context_section
from platform_chat.context import SYSTEM_PROMPT
from workflow_chat.services.catalog_prompt import format_catalog_sections

PLATFORM_AGENT_NAME = "PlatformChat"
from platform_chat.services.tools import bind_user, get_tools_for_page

logger = logging.getLogger(__name__)

# Module-level LLM instance cache — avoids re-initialising AzureChatOpenAI on every
# request for the same user+model pair.  Keyed on "user_id:model_name".
# Per-worker (not shared across processes); evicted when the worker restarts.
_llm_cache: dict[str, Any] = {}
_llm_cache_lock = threading.Lock()

CHAT_LIMIT = 20


def _stream_chunk_text(chunk) -> str:
    """Extract plain text from an AIMessageChunk (str or content-block list)."""
    content = getattr(chunk, "content", None)
    if not content:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
        return "".join(parts)
    return str(content)


def _message_text(message) -> str:
    """Extract display text from a LangChain message object."""
    content = getattr(message, "content", None)
    if not content:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text", ""))
        return "".join(parts)
    return str(content)


def _tool_output_text(raw_output) -> str:
    if hasattr(raw_output, "content"):
        return _message_text(raw_output)
    if isinstance(raw_output, str):
        return raw_output
    return str(raw_output) if raw_output else ""


class PlatformChatAgent:
    def __init__(self, metadata: dict):
        self.user_id = metadata.get("user_id")
        self.user = metadata.get("user")
        self.model_name = str(metadata.get("model", "gpt-5.4-mini"))
        self.page_context = metadata.get("page_context")
        self.catalog = metadata.get("catalog")
        self.session_id = metadata.get("session_id")
        self.username = metadata.get("username", "Anonymous")
        self.workflow = metadata.get("workflow")
        self.enable_tracing = bool(metadata.get("enable_tracing", True))
        self.had_workflow_editor = self.workflow is not None  # always set for platform chat sessions

        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config["deployment_name"] = self.model_name
        llm_config["model_name"] = self.model_name
        llm_config.setdefault("llm_kwargs", {})
        llm_config["llm_kwargs"]["temperature"] = 0.1
        llm_config["llm_kwargs"]["streaming"] = True
        llm_config["llm_kwargs"].pop("max_tokens", None)
        llm_config["llm_kwargs"].pop("max_completion_tokens", None)

        llm_key = f"{self.user_id}:{self.model_name}"
        with _llm_cache_lock:
            if llm_key not in _llm_cache:
                _llm_cache[llm_key] = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)
            self.llm = _llm_cache[llm_key]
        if self.llm is None:
            raise ValueError(f"Model '{self.model_name}' is not available for this account.")

        page = (self.page_context or {}).get("page", "other")
        tools = get_tools_for_page(
            page=page,
            workflow=self.workflow,
            catalog=self.catalog,
        )
        system_content = SYSTEM_PROMPT + page_context_section(
            self.page_context, canvas=self.workflow
        )
        if self.catalog:
            sections = format_catalog_sections(self.catalog)
            system_content += (
                "\n\n"
                + sections["toolkit_tools_section"]
                + "\n"
                + sections["agent_tools_section"]
                + "\n"
                + sections["mcp_tools_section"]
                + sections["agents_catalog_section"]
            )
        self.langfuse_handler = CallbackHandler()
        self.agent = create_agent(
            model=self.llm,
            tools=tools,
            system_prompt=system_content,
        ).with_config({"recursion_limit": 15})

    @classmethod
    async def create(cls, metadata: dict) -> "PlatformChatAgent":
        return cls(metadata)

    async def execute_stream(
        self,
        message: str,
        action_events_out: Optional[list] = None,
    ) -> AsyncGenerator[dict, None]:
        """Stream chunks, tool lifecycle events, actions, and a final done payload."""
        memory = await get_chat_memory(self.user_id, self.session_id, PLATFORM_AGENT_NAME)
        messages = build_messages_from_memory(memory, None)
        messages.append(HumanMessage(content=message))

        full_response = ""
        total_tokens = 0
        input_tokens = 0
        output_tokens = 0
        action_events = action_events_out if action_events_out is not None else []
        last_chain_messages = None

        try:
            observation_ctx = (
                langfuse.start_as_current_observation(as_type="span", name="PlatformChat")
                if self.enable_tracing
                else nullcontext()
            )
            attributes_ctx = (
                propagate_attributes(
                    session_id=self.session_id,
                    user_id=self.username,
                    metadata={"agent": PLATFORM_AGENT_NAME, "model": self.model_name},
                )
                if self.enable_tracing
                else nullcontext()
            )
            with observation_ctx as root_span:
                with attributes_ctx:
                    with get_openai_callback() as cb:
                        async for event in self.agent.astream_events(
                            {"messages": messages},
                            version="v2",
                            config={"callbacks": [self.langfuse_handler]},
                        ):
                            etype = event.get("event")

                            if etype in ("on_tool_start", "on_tool_end", "on_tool_error"):
                                name = event.get("name", "tool")
                                run_id = event.get("run_id")

                            if etype == "on_tool_start":
                                inp = event["data"].get("input", {})
                                try:
                                    if isinstance(inp, dict) and len(json.dumps(inp, default=str)) > 500:
                                        inp = {"_truncated": True}
                                except (TypeError, ValueError):
                                    inp = {"_truncated": True}
                                yield {
                                    "type": "tool_start",
                                    "tool": name,
                                    "run_id": run_id,
                                    "input": inp,
                                }

                            elif etype == "on_tool_end":
                                raw_output = event["data"].get("output", "")
                                output_text = _tool_output_text(raw_output)
                                status = "error" if output_text.startswith("Error:") else "ok"
                                try:
                                    parsed = (
                                        json.loads(output_text)
                                        if output_text
                                        else None
                                    )
                                    if isinstance(parsed, dict) and parsed.get("error"):
                                        status = "error"
                                    if isinstance(parsed, dict) and "action_type" in parsed:
                                        ae = {
                                            "type": "action",
                                            "action_type": parsed["action_type"],
                                            "data": parsed.get("data", {}),
                                        }
                                        action_events.append(ae)
                                        yield ae
                                except (json.JSONDecodeError, TypeError):
                                    pass
                                yield {
                                    "type": "tool_end",
                                    "tool": name,
                                    "run_id": run_id,
                                    "status": status,
                                }

                            elif etype == "on_tool_error":
                                yield {
                                    "type": "tool_end",
                                    "tool": name,
                                    "run_id": run_id,
                                    "status": "error",
                                }

                            elif etype == "on_chat_model_stream":
                                chunk = event["data"].get("chunk")
                                text = _stream_chunk_text(chunk) if chunk else ""
                                if text:
                                    full_response += text
                                    yield {"type": "chunk", "content": text}

                            elif etype == "on_chat_model_end":
                                output = event["data"].get("output")
                                if output and hasattr(output, "usage_metadata") and output.usage_metadata:
                                    um = output.usage_metadata
                                    inp = getattr(um, "input_tokens", 0) or 0
                                    out = getattr(um, "output_tokens", 0) or 0
                                    input_tokens += inp
                                    output_tokens += out
                                    total_tokens += inp + out

                            elif etype == "on_chain_end":
                                output = event.get("data", {}).get("output")
                                if isinstance(output, dict) and "messages" in output:
                                    last_chain_messages = output["messages"]

                        if not full_response and last_chain_messages:
                            for msg in reversed(last_chain_messages):
                                text = _message_text(msg)
                                if text and not getattr(msg, "tool_calls", None):
                                    full_response = text
                                    # Model returned a complete message without token
                                    # events — emit in small slices so SSE/UI can update.
                                    step = 24
                                    for i in range(0, len(text), step):
                                        piece = text[i : i + step]
                                        yield {"type": "chunk", "content": piece}
                                        await asyncio.sleep(0)
                                    break

                        if self.enable_tracing and root_span is not None:
                            root_span.update(
                                input={"message": message},
                                output={"response": full_response[:2000]},
                            )

                    if cb.total_tokens:
                        total_tokens = max(total_tokens, cb.total_tokens)
                    if cb.prompt_tokens:
                        input_tokens = max(input_tokens, cb.prompt_tokens)
                    if cb.completion_tokens:
                        output_tokens = max(output_tokens, cb.completion_tokens)

            if self.enable_tracing:
                langfuse.flush()
        except Exception as exc:
            logger.exception("PlatformChatAgent.execute_stream error")
            yield {"type": "error", "message": str(exc)}
            return

        # Persist before emitting done so a quick page refresh still finds the turn.
        try:
            await self._save_turn(message, full_response, action_events)
        except Exception as exc:
            logger.exception("PlatformChatAgent._save_turn error")
            yield {"type": "error", "message": str(exc)}
            return

        metainfo = {"total_tokens": total_tokens}
        if input_tokens:
            metainfo["input_tokens"] = input_tokens
        if output_tokens:
            metainfo["output_tokens"] = output_tokens
        done_payload = {
            "type": "done",
            "session_id": self.session_id,
            "tab_id": self.session_id,
            "metainfo": metainfo,
        }
        yield done_payload

    async def _save_turn(self, user_message: str, assistant_message: str, action_events: list):
        ai_entry = {"role": "ai", "content": assistant_message}
        if action_events:
            ai_entry["action_data"] = [
                {"action_type": a["action_type"], "data": a.get("data", {})}
                for a in action_events
                if a.get("type") == "action"
            ]

        new_messages = [
            {"role": "user", "content": user_message},
            ai_entry,
        ]

        memory = await get_chat_memory(self.user_id, self.session_id, PLATFORM_AGENT_NAME)
        current_history = memory["history"] + new_messages
        summary = memory["summary"]
        reset_window = False

        if len(current_history) > CHAT_LIMIT:
            from hub.core.agents.ConversationalAgent import ConversationalAgent

            summarizer = ConversationalAgent(
                {
                    "user_id": self.user_id,
                    "model": self.model_name,
                }
            )
            new_summary = await summarize_messages(
                summarizer, current_history, memory["summary"] or ""
            )
            if new_summary and new_summary.strip():
                summary = new_summary
                reset_window = True

        await save_chat_to_db(
            user_id=self.user_id,
            tab_id=self.session_id,
            agent_name=PLATFORM_AGENT_NAME,
            user_msg=user_message,
            new_messages=new_messages,
            summary=summary,
            reset_window=reset_window,
        )
