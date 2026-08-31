"""Load chat history for Teams /history command."""

from __future__ import annotations

from hub.core.agents.PlatformChatAgent import PLATFORM_AGENT_NAME


def format_session_history(user, session_id: str, limit: int = 10) -> str:
    from agents.models import ChatHistory

    try:
        chat = ChatHistory.objects.get(
            tab_id=session_id,
            user=user,
            agent_name=PLATFORM_AGENT_NAME,
            is_deleted=False,
        )
    except ChatHistory.DoesNotExist:
        return "No conversation history for this Teams chat yet."

    messages = chat.chat_history or []
    if not messages:
        return "No messages in this session yet."

    lines = [f"**Recent messages** (session `{session_id[:20]}...`):\n"]
    for msg in messages[-limit:]:
        role = msg.get("from") or msg.get("role", "user")
        label = "You" if role == "user" else "Assistant"
        content = msg.get("message") or msg.get("content", "")
        if content:
            preview = content[:500] + ("..." if len(content) > 500 else "")
            lines.append(f"**{label}:** {preview}\n")
    return "\n".join(lines)
