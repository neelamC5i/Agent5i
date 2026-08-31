import importlib
import inspect
import asyncio

from django.apps import AppConfig

from hub.schemas.agents_schemas import BaseInput
from hub.utils.logging_handler import logging
from hub.utils.async_utils import run_async_in_new_thread
from hub.core.toolkit.toolkit import ToolKit
from hub.core import agent_cache
from hub.utils.metadata_utils import parse_bool

logger = logging.getLogger(__name__)


async def _run_agent(agent_class, metadata, user_input):
    """
    Retrieve (or create and cache) an agent instance, then execute it.

    Agent instances are cached by a hash of their structural config so that
    repeated calls from the same user with the same agent settings reuse the
    already-compiled LangGraph workflow — eliminating the cold-start cost.

    Execution:
      - async execute()  → awaited directly
      - sync execute()   → run via asyncio.to_thread so that any
                           async_to_sync inside it (e.g. SkeletonGraphAgent)
                           runs in a loop-free thread instead of clashing
                           with our own running loop.
    """
    cache_key = agent_cache.make_cache_key(agent_class.__name__, metadata)
    agent = agent_cache.get(cache_key)

    if agent is None:
        use_async_create = (
            hasattr(agent_class, 'create')
            and parse_bool(metadata.get('use_mcp_tools'), default=False)
        )
        if use_async_create:
            logger.info(f"[AgentCache] MISS — {agent_class.__name__}.create() (MCP path)")
            agent = await agent_class.create(metadata)
        else:
            logger.info(f"[AgentCache] MISS — {agent_class.__name__}() constructor")
            agent = agent_class(metadata)
        agent_cache.put(cache_key, agent)
    else:
        logger.info(f"[AgentCache] HIT — reusing cached {agent_class.__name__}")

    if inspect.iscoroutinefunction(agent.execute):
        return await agent.execute(user_input, metadata)

    return await asyncio.to_thread(agent.execute, user_input, metadata)


class HubConfig(AppConfig):
    name = 'hub'


def main(input_payload: BaseInput) -> str:
    input_payload_dict = {**input_payload.model_dump()}
    name = input_payload_dict["name"]
    user_input = input_payload_dict["user_input"]
    _type = input_payload_dict["type"]
    metadata = input_payload_dict.get("metadata", {})

    logger.info(f"[MAIN] Processing request - Type: {_type}, Name: {name}")

    if _type == "agents":
        mode = metadata["mode"]
        logger.info(f"[MAIN] Agent mode: {mode}")

        if mode == "single":
            agent_module = importlib.import_module(f'hub.core.agents.{name}')
            agent_class = getattr(agent_module, name)
            logger.info(f"[MAIN] Running agent: {name}")
            response = run_async_in_new_thread(
                lambda: _run_agent(agent_class, metadata, user_input)
            )
        else:
            response = {
                "success": False,
                "message": f"Unsupported agent mode: {mode}",
                "metainfo": {"error": "unsupported_mode"},
            }

    elif _type == "tools":
        logger.info(f"[MAIN] Executing tool: {name}")
        response = ToolKit().execute_tool(name, metadata)

    else:
        logger.warning(f"[MAIN] Unsupported request type: {_type}")
        response = {
            "success": False,
            "message": f"Unsupported request type: {_type}",
            "metainfo": {"error": "unsupported_type"},
        }

    logger.info(f"[MAIN] Request completed for: {name}")
    return response


async def stream_main(input_payload: BaseInput):
    """Async generator version of main() that streams response chunks."""
    d = input_payload.model_dump()
    name = d["name"]
    user_input = d["user_input"]
    metadata = d.get("metadata", {})

    if d["type"] == "agents" and metadata.get("mode") == "single":
        agent_module = importlib.import_module(f'hub.core.agents.{name}')
        agent_class = getattr(agent_module, name)

        cache_key = agent_cache.make_cache_key(agent_class.__name__, metadata)
        agent = agent_cache.get(cache_key)

        if agent is None:
            use_async_create = (
                hasattr(agent_class, 'create')
                and parse_bool(metadata.get('use_mcp_tools'), default=False)
            )
            agent = await agent_class.create(metadata) if use_async_create else agent_class(metadata)
            logger.info(f"[AgentCache] MISS (stream) — created {agent_class.__name__}")
            agent_cache.put(cache_key, agent)
        else:
            logger.info(f"[AgentCache] HIT (stream) — reusing cached {agent_class.__name__}")

        if hasattr(agent, "execute_stream"):
            async for chunk in agent.execute_stream(user_input, metadata):
                yield chunk
        else:
            if inspect.iscoroutinefunction(agent.execute):
                response = await agent.execute(user_input, metadata)
            else:
                response = await asyncio.to_thread(agent.execute, user_input, metadata)
            message = response.get("message", "") if isinstance(response, dict) else str(response)
            if message:
                yield {"type": "chunk", "content": message}
            yield {
                "type": "done",
                "session_id": response.get("session_id") if isinstance(response, dict) else None,
                "message": message,
                "metainfo": response.get("metainfo", {}) if isinstance(response, dict) else {},
            }
    else:
        yield {
            "type": "error",
            "message": f"Streaming not supported for type={d['type']} mode={metadata.get('mode')}",
        }