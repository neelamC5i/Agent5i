"""Build Bot Framework reply activities from platform-chat results."""

from __future__ import annotations

from platform_chat.services.turn_collector import TurnResult
from teams_bot.adapter import split_teams_message
from teams_bot.cards import build_action_attachments


def build_reply_activity(
    activity: dict,
    result: TurnResult,
) -> dict:
    """Build the first Bot Framework message activity for a platform-chat turn."""
    text = result.error or result.message or result.text or "Done."
    parts = split_teams_message(text)
    reply: dict = {
        "type": "message",
        "text": parts[0],
        "from": activity.get("recipient"),
        "conversation": activity.get("conversation"),
        "recipient": activity.get("from"),
        "channelId": activity.get("channelId", "msteams"),
    }
    if result.actions:
        reply["attachments"] = build_action_attachments(result.actions)
    return reply


def build_extra_message_parts(result: TurnResult) -> list[str]:
    """Return additional message parts when the reply exceeds Teams limits."""
    text = result.error or result.message or result.text or ""
    parts = split_teams_message(text)
    return parts[1:] if len(parts) > 1 else []
