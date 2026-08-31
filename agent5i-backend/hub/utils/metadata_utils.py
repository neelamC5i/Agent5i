"""Helpers for normalizing agent metadata values from HTTP/JSON payloads."""

from __future__ import annotations

import json
from typing import Any


def parse_bool(value: Any, default: bool = False) -> bool:
    """
    Coerce metadata booleans from API/form payloads.

    Frontend often sends ``JSON.stringify(false)`` → the string ``"false"``,
    which is truthy in Python and incorrectly enables MCP tools.
    """
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return default
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, bool):
                return parsed
        except (json.JSONDecodeError, ValueError):
            pass
        lowered = stripped.lower()
        if lowered in ("true", "1", "yes", "on"):
            return True
        if lowered in ("false", "0", "no", "off"):
            return False
    return default
