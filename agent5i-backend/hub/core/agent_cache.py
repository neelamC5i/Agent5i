import hashlib
import json
import threading
from typing import Any, Dict, Optional

from hub.utils.logging_handler import logging

logger = logging.getLogger(__name__)

# Metadata keys that fully determine agent structure (graph compilation + LLM config).
# Per-request fields (chat_history, session_id, username, file_path, memories,
# expected_output, input_variables values) are deliberately excluded.
_STRUCTURAL_KEYS = frozenset({
    "provider",
    "model",
    "temperature",
    "tokens",
    "system_prompt",
    "rules",
    "tools",
    "outputType",
    "use_mcp_tools",
    "mcp_tools",
    "agent_name",
    "skills",
    "guardrails",
    "evaluator_switch",
    "evaluator_max_retries",
    "mode",
})

_MAX_CACHED_AGENTS = 100

_cache: Dict[str, Any] = {}
_lock = threading.Lock()


def make_cache_key(agent_class_name: str, metadata: Dict[str, Any]) -> str:
    """Return a stable SHA-256 key for the given agent class + structural metadata."""
    payload: Dict[str, Any] = {
        "__class__": agent_class_name,
        "__user__": str(metadata.get("user_id", "")),
    }
    for k in _STRUCTURAL_KEYS:
        if k in metadata:
            payload[k] = metadata[k]

    # Include variable *names* only — not their runtime values
    iv = metadata.get("input_variables", [])
    if isinstance(iv, list):
        payload["__iv_names__"] = sorted(
            v.get("name", "") for v in iv if isinstance(v, dict)
        )

    raw = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()


def get(key: str) -> Optional[Any]:
    with _lock:
        return _cache.get(key)


def put(key: str, agent: Any) -> None:
    with _lock:
        if len(_cache) >= _MAX_CACHED_AGENTS:
            evict_key = next(iter(_cache))
            del _cache[evict_key]
            logger.info("[AgentCache] Evicted oldest entry (cache full at %d)", _MAX_CACHED_AGENTS)
        _cache[key] = agent
        logger.info("[AgentCache] Cached agent instance, total=%d", len(_cache))


def invalidate(key: str) -> bool:
    with _lock:
        return _cache.pop(key, None) is not None


def clear() -> None:
    with _lock:
        _cache.clear()
    logger.info("[AgentCache] Cache cleared")


def size() -> int:
    with _lock:
        return len(_cache)
