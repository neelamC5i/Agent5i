"""Teams conversation → platform-chat session mapping."""

from __future__ import annotations

import hashlib
import uuid

from django.core.cache import cache

SESSION_CACHE_PREFIX = "teams_session_uuid_"
SESSION_CACHE_TTL = 60 * 60 * 24 * 30  # 30 days


def _conversation_id(activity: dict) -> str:
    conversation = activity.get("conversation") or {}
    return conversation.get("id") or "unknown"


def _generate_deterministic_uuid(conversation_id: str) -> str:
    """Generate a deterministic UUID from conversation ID for consistent session mapping."""
    namespace = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")  # UUID namespace
    return str(uuid.uuid5(namespace, f"teams-{conversation_id}"))


def get_session_id(activity: dict) -> str:
    """Stable platform-chat session id (UUID) for this Teams conversation."""
    conv_id = _conversation_id(activity)
    cache_key = f"{SESSION_CACHE_PREFIX}{conv_id}"
    
    # Check if there's an existing session UUID in cache
    session_uuid = cache.get(cache_key)
    if session_uuid:
        return session_uuid
    
    # Generate a deterministic UUID for this conversation
    session_uuid = _generate_deterministic_uuid(conv_id)
    cache.set(cache_key, session_uuid, SESSION_CACHE_TTL)
    return session_uuid


def reset_session(activity: dict) -> str:
    """Start a new platform-chat session for this Teams conversation."""
    conv_id = _conversation_id(activity)
    cache_key = f"{SESSION_CACHE_PREFIX}{conv_id}"
    
    # Generate a new random UUID for the new session
    session_uuid = str(uuid.uuid4())
    cache.set(cache_key, session_uuid, SESSION_CACHE_TTL)
    return session_uuid
