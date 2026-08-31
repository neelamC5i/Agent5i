"""Helpers for extracting display text from LangChain message/chunk content."""

from __future__ import annotations

from typing import Any


def message_content_text(content: Any) -> str:
    """Extract plain text from message content (str or provider content-block list)."""
    if not content:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(str(item.get("text", "")))
                elif "text" in item and item.get("type") not in ("tool_use",):
                    parts.append(str(item.get("text", "")))
        return "".join(parts)
    return str(content)


def stream_chunk_text(chunk) -> str:
    """Extract plain text from an AIMessageChunk (str or content-block list)."""
    if chunk is None:
        return ""
    return message_content_text(getattr(chunk, "content", None))
