"""Adaptive Cards for platform-chat action events."""

from __future__ import annotations

from typing import Any

_ACTION_LABELS = {
    "agent_created": "Agent created",
    "agent_edited": "Agent updated",
    "orchestration_created": "Orchestration created",
    "orchestration_edited": "Orchestration updated",
    "schedule_created": "Schedule created",
    "execution_result": "Execution result",
    "curl_generated": "API curl generated",
}


def _action_title(action_type: str) -> str:
    return _ACTION_LABELS.get(action_type, action_type.replace("_", " ").title())


def build_action_card(action: dict) -> dict:
    """Build an Adaptive Card attachment for a platform-chat action event."""
    action_type = action.get("action_type", "action")
    data = action.get("data") or {}
    title = _action_title(action_type)

    body: list[dict[str, Any]] = [
        {"type": "TextBlock", "text": title, "weight": "Bolder", "size": "Medium"},
    ]
    for key, value in data.items():
        if value is None or value == "":
            continue
        body.append(
            {
                "type": "FactSet",
                "facts": [{"title": str(key), "value": str(value)[:500]}],
            }
        )

    return {
        "contentType": "application/vnd.microsoft.card.adaptive",
        "content": {
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "type": "AdaptiveCard",
            "version": "1.4",
            "body": body,
        },
    }


def build_action_attachments(actions: list[dict]) -> list[dict]:
    return [build_action_card(action) for action in actions]
