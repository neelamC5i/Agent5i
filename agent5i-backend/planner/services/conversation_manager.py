"""
Conversation Manager Service.

Handles conversation persistence, state management, and message history.
Migrated from FastAPI/SQLAlchemy to Django ORM.
"""

import logging
from datetime import timezone
from typing import Any, Dict, List, Optional

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone as dj_timezone

from planner.models import Conversation

logger = logging.getLogger(__name__)


class ConversationManager:
    """
    Manages conversation persistence and state.

    Features:
    - Create / load / list conversations
    - Add messages to conversation history
    - Store current and reimagined blueprints
    - Track conversation state machine
    """

    @staticmethod
    def _auto_title(message: str, max_len: int = 50) -> str:
        """Derive a short title from the first user message."""
        text = message.strip().replace("\n", " ")
        if len(text) <= max_len:
            return text
        return text[:max_len].rsplit(" ", 1)[0] + "..."

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    @classmethod
    def create_conversation(
        cls,
        user,
        domain: str,
        initial_message: Optional[str] = None,
    ) -> Conversation:
        """Create a new conversation with an auto-generated title."""
        from planner.services.chat_graph.state import init_conversation_state

        cs = init_conversation_state(domain)
        title = cls._auto_title(initial_message) if initial_message else ""

        messages: List[Dict[str, Any]] = []
        if initial_message:
            messages = [{
                "role": "user",
                "content": initial_message,
                "timestamp": dj_timezone.now().isoformat(),
            }]
            cs["turn_count"] = cs.get("turn_count", 0) + 1

        conversation = Conversation.objects.create(
            user=user,
            domain=domain,
            title=title,
            messages=messages,
            conversation_state=cs,
        )
        logger.info(
            "conversation_created conversation_id=%s user_id=%s domain=%s initial_message=%s",
            conversation.id, user.id, domain, bool(initial_message),
        )
        return conversation

    # ------------------------------------------------------------------
    # Retrieve
    # ------------------------------------------------------------------

    @staticmethod
    def get_conversation(conversation_id, user) -> Optional[Conversation]:
        """Get conversation by ID scoped to user."""
        try:
            return Conversation.objects.get(id=conversation_id, user=user)
        except Conversation.DoesNotExist:
            logger.debug(
                "conversation_not_found conversation_id=%s user_id=%s",
                conversation_id, user.id,
            )
            return None

    @staticmethod
    def get_active_conversation(user, domain: str) -> Optional[Conversation]:
        """Get most recent active conversation for user in a domain."""
        return (
            Conversation.objects.filter(user=user, domain=domain, is_active=True)
            .order_by("-updated_at")
            .first()
        )

    @staticmethod
    def list_conversations(
        user,
        limit: int = 50,
        offset: int = 0,
    ) -> QuerySet:
        """Return conversations for a user ordered by most-recently updated."""
        return (
            Conversation.objects.filter(user=user, is_active=True)
            .order_by("-updated_at")[offset: offset + limit]
        )

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    @staticmethod
    def add_message(
        conversation: Conversation,
        role: str,
        content: str,
    ) -> Conversation:
        """Append a message to the conversation.

        Re-reads the row under a row-level lock before appending so two
        concurrent turns can't read the same messages list and clobber each
        other's append (a dropped message / rewound turn_count). Same pattern
        as ``update_state``.
        """
        now = dj_timezone.now()
        with transaction.atomic():
            locked = (
                Conversation.objects.select_for_update().get(pk=conversation.pk)
            )
            messages = list(locked.messages or [])
            messages.append({
                "role": role,
                "content": content,
                "timestamp": now.isoformat(),
            })
            locked.messages = messages
            locked.last_message_at = now

            cs = dict(locked.conversation_state or {})
            # Increment turn count for user messages
            if role == "user":
                cs["turn_count"] = cs.get("turn_count", 0) + 1
                locked.conversation_state = cs

            locked.save(update_fields=[
                "messages", "last_message_at", "conversation_state", "updated_at",
            ])
            # Reflect the persisted result onto the caller's in-memory instance.
            conversation.messages = messages
            conversation.last_message_at = locked.last_message_at
            conversation.conversation_state = cs
            conversation.updated_at = locked.updated_at
        logger.debug(
            "conversation_message_added conversation_id=%s role=%s message_count=%d turn_count=%s",
            conversation.id, role, len(messages), cs.get("turn_count"),
        )
        return conversation

    @staticmethod
    def update_blueprint(
        conversation: Conversation,
        blueprint: Dict[str, Any],
    ) -> Conversation:
        """Update current blueprint in conversation.

        Re-reads the row under a row-level lock before merging into
        conversation_state so a concurrent turn's state changes (turn_count,
        tracker, refinement feedback) aren't clobbered. Same pattern as
        ``update_state``.
        """
        now = dj_timezone.now()
        with transaction.atomic():
            locked = (
                Conversation.objects.select_for_update().get(pk=conversation.pk)
            )
            locked.current_blueprint = blueprint
            locked.last_edited_at = now

            cs = dict(locked.conversation_state or {})
            cs["current_blueprint"] = blueprint
            cs["blueprint_generated"] = True
            cs["ready_to_generate"] = True
            locked.conversation_state = cs

            locked.save(update_fields=[
                "current_blueprint", "last_edited_at", "conversation_state", "updated_at",
            ])
            # Reflect the persisted result onto the caller's in-memory instance.
            conversation.current_blueprint = blueprint
            conversation.last_edited_at = locked.last_edited_at
            conversation.conversation_state = cs
            conversation.updated_at = locked.updated_at
        logger.info(
            "conversation_blueprint_updated conversation_id=%s node_count=%d edge_count=%d",
            conversation.id,
            len(blueprint.get("nodes") or []),
            len(blueprint.get("edges") or []),
        )
        return conversation

    @staticmethod
    def update_reimagined_blueprint(
        conversation: Conversation,
        reimagined_blueprint: Dict[str, Any],
    ) -> Conversation:
        """Persist the reimagined/enhanced process blueprint."""
        conversation.reimagined_blueprint = reimagined_blueprint
        conversation.last_reimagined_at = dj_timezone.now()
        conversation.save(update_fields=[
            "reimagined_blueprint", "last_reimagined_at", "updated_at",
        ])
        logger.info(
            "conversation_reimagined_blueprint_updated conversation_id=%s node_count=%d edge_count=%d",
            conversation.id,
            len(reimagined_blueprint.get("nodes") or []),
            len(reimagined_blueprint.get("edges") or []),
        )
        return conversation

    @staticmethod
    def update_state(
        conversation: Conversation,
        state_updates: Dict[str, Any],
    ) -> Conversation:
        """Merge state_updates into the persisted conversation_state atomically.

        Previously this wholesale-replaced the blob, so two concurrent requests
        on the same conversation could clobber each other (rewound turn_count,
        lost refinement feedback). We now re-read the row under a row-level lock
        and shallow-merge the incoming keys. Top-level keys (tracker,
        blueprint_generated, current_blueprint, etc.) are replaced as units,
        which matches how the LangGraph pipeline writes them.
        """
        with transaction.atomic():
            locked = (
                Conversation.objects.select_for_update().get(pk=conversation.pk)
            )
            merged = dict(locked.conversation_state or {})
            merged.update(state_updates or {})
            locked.conversation_state = merged
            locked.save(update_fields=["conversation_state", "updated_at"])
            # Reflect the merged result onto the caller's in-memory instance so
            # references held after this call see the persisted state.
            conversation.conversation_state = merged
            conversation.updated_at = locked.updated_at
        logger.debug(
            "conversation_state_updated conversation_id=%s updated_keys=%s",
            conversation.id, sorted((state_updates or {}).keys()),
        )
        return conversation

    @staticmethod
    def rename_conversation(
        conversation: Conversation,
        new_title: str,
    ) -> Conversation:
        """Rename a conversation."""
        conversation.title = new_title
        conversation.last_edited_at = dj_timezone.now()
        conversation.save(update_fields=["title", "last_edited_at", "updated_at"])
        logger.info("conversation_renamed conversation_id=%s", conversation.id)
        return conversation

    @staticmethod
    def archive_conversation(conversation: Conversation) -> Conversation:
        """Archive (deactivate) a conversation."""
        conversation.is_active = False
        conversation.save(update_fields=["is_active", "updated_at"])
        logger.info("conversation_archived conversation_id=%s", conversation.id)
        return conversation
