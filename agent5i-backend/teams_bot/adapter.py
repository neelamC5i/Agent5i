"""Execute a platform-chat turn for Microsoft Teams."""

from __future__ import annotations

import asyncio
import logging
from contextlib import nullcontext

from langfuse import propagate_attributes

from administration.utils import check_model_access
from langfuse_client import langfuse
from platform_chat.context import normalize_page_context
from platform_chat.services.agent import stream_platform_chat
from platform_chat.services.turn_collector import TurnResult, collect_platform_chat_turn
from teams_bot.connector import send_typing_indicator

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gpt-5.4-mini"
TEAMS_MESSAGE_LIMIT = 25000


async def run_teams_turn(
    user,
    message: str,
    session_id: str,
    model: str = DEFAULT_MODEL,
    *,
    activity: dict | None = None,
    enable_tracing: bool = True,
) -> TurnResult:
    """Run one platform-chat turn and return aggregated result for Teams."""
    if not check_model_access(user, model):
        return TurnResult(
            error=f"You do not have access to model '{model}'.",
        )

    page_context = normalize_page_context({"page": "other"})
    username = user.username if getattr(user, "is_authenticated", False) else "Anonymous"

    observation_ctx = (
        langfuse.start_as_current_observation(as_type="span", name="TeamsBotTurn")
        if enable_tracing
        else nullcontext()
    )
    attributes_ctx = (
        propagate_attributes(
            session_id=session_id,
            user_id=username,
            metadata={"source": "teams_bot", "model": model},
        )
        if enable_tracing
        else nullcontext()
    )

    typing_task = None
    if activity:
        typing_task = asyncio.create_task(send_typing_indicator(activity))

    try:
        with observation_ctx as span, attributes_ctx:
            stream = stream_platform_chat(
                user=user,
                message=message,
                session_id=session_id,
                model=model,
                page_context=page_context,
                enable_tracing=enable_tracing,
                await_background_work=True,
            )
            result = await collect_platform_chat_turn(stream)
            if enable_tracing and span is not None:
                span.update(input=message, output=result.message or result.text)
        if enable_tracing:
            langfuse.flush()
        result.session_id = session_id
        return result
    finally:
        if typing_task:
            typing_task.cancel()


def split_teams_message(text: str, limit: int = TEAMS_MESSAGE_LIMIT) -> list[str]:
    """Split long replies to fit Teams message size limits."""
    if len(text) <= limit:
        return [text]
    parts = []
    while text:
        if len(text) <= limit:
            parts.append(text)
            break
        split_at = text.rfind("\n", 0, limit)
        if split_at <= 0:
            split_at = limit
        parts.append(text[:split_at])
        text = text[split_at:].lstrip("\n")
    return parts
