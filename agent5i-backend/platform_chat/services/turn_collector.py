"""
Drain a platform-chat SSE event stream into a single TurnResult.

Shared by Teams bot and any future non-SSE clients.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any


@dataclass
class TurnResult:
    """Accumulated state after a streamed platform-chat turn."""

    text: str = ""
    message: str = ""
    session_id: str | None = None
    db_id: int | None = None
    total_tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    workflow: dict | None = None
    error: str | None = None
    actions: list[dict[str, Any]] = field(default_factory=list)
    tool_status: str | None = None


async def collect_platform_chat_turn(
    event_stream: AsyncIterator[dict],
) -> TurnResult:
    """Consume ``stream_platform_chat`` events and return aggregated state."""
    result = TurnResult()
    async for chunk in event_stream:
        event_type = chunk.get("type")
        if event_type == "chunk":
            result.text += chunk.get("content", "")
        elif event_type == "tool_start":
            tool_name = chunk.get("tool", "tool")
            result.tool_status = f"Running `{tool_name}`..."
        elif event_type == "tool_end":
            result.tool_status = None
        elif event_type == "action":
            result.actions.append(chunk)
        elif event_type == "done":
            result.message = chunk.get("message", result.text)
            result.session_id = chunk.get("session_id")
            result.db_id = chunk.get("db_id")
            result.workflow = chunk.get("workflow")
            meta = chunk.get("metainfo") or {}
            result.total_tokens = meta.get("total_tokens", 0)
            result.input_tokens = meta.get("input_tokens", 0)
            result.output_tokens = meta.get("output_tokens", 0)
        elif event_type == "error":
            result.error = chunk.get("message", "Unknown error")
    if not result.message and result.text:
        result.message = result.text
    return result
