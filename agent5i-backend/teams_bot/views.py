"""Microsoft Teams Bot Framework messaging endpoint."""

from __future__ import annotations

import json
import logging
from collections import OrderedDict
from threading import Lock

from asgiref.sync import async_to_sync, sync_to_async
from django.conf import settings
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from teams_bot.adapter import DEFAULT_MODEL, run_teams_turn
from teams_bot.auth import validate_bot_framework_token
from teams_bot.exceptions import (
    BotFrameworkAuthError,
    TeamsBotError,
    TeamsEmailMismatchError,
    TeamsUserNoAccessError,
    TeamsUserNotProvisionedError,
)
from teams_bot.connector import send_activity, send_message
from teams_bot.history import format_session_history
from teams_bot.replies import build_extra_message_parts, build_reply_activity
from teams_bot.session import get_session_id, reset_session
from teams_bot.user_resolver import resolve_user_from_activity

logger = logging.getLogger(__name__)

# Idempotency: Track processed activity IDs to avoid duplicate processing
# (Teams/Bot Framework can sometimes send duplicate webhooks)
_PROCESSED_ACTIVITIES_LOCK = Lock()
_PROCESSED_ACTIVITIES: OrderedDict[str, bool] = OrderedDict()
_MAX_PROCESSED_ACTIVITIES = 1000


def _mark_activity_processed(activity_id: str) -> bool:
    """
    Mark an activity as processed. Returns True if this is a new activity,
    False if it was already processed (duplicate).
    """
    if not activity_id:
        return True  # No ID to check, allow processing

    with _PROCESSED_ACTIVITIES_LOCK:
        if activity_id in _PROCESSED_ACTIVITIES:
            logger.info("Skipping duplicate activity: %s", activity_id)
            return False

        _PROCESSED_ACTIVITIES[activity_id] = True

        # Limit cache size to avoid memory issues
        while len(_PROCESSED_ACTIVITIES) > _MAX_PROCESSED_ACTIVITIES:
            _PROCESSED_ACTIVITIES.popitem(last=False)

        return True


def _teams_enabled() -> bool:
    return getattr(settings, "TEAMS_BOT_ENABLED", False)


def _error_activity(activity: dict, text: str) -> dict:
    return {
        "type": "message",
        "text": text,
        "from": activity.get("recipient"),
        "conversation": activity.get("conversation"),
        "recipient": activity.get("from"),
        "channelId": activity.get("channelId", "msteams"),
    }


def _welcome_activity(activity: dict) -> dict:
    return _error_activity(
        activity,
        "Welcome to Agent5i. Send a message to start, or use /new to reset this chat.",
    )


def _is_greeting(text: str) -> bool:
    normalized = text.strip().lower()
    return normalized in {"hi", "hello", "hey", "hi!", "hello!", "hey!"}


def _should_send_welcome(activity: dict) -> bool:
    activity_type = activity.get("type")
    if activity_type == "installationUpdate":
        return (activity.get("action") or "").lower() == "add"

    if activity_type != "conversationUpdate":
        return False

    members_added = activity.get("membersAdded") or []
    bot_id = ((activity.get("recipient") or {}).get("id") or "").strip()
    for member in members_added:
        member_id = ((member or {}).get("id") or "").strip()
        if member_id and member_id != bot_id:
            return True
    return False


def _user_facing_error(exc: TeamsBotError) -> str:
    if isinstance(exc, TeamsUserNotProvisionedError):
        return (
            "Your Agent5i account is not provisioned for this email. "
            "Please contact your administrator."
        )
    if isinstance(exc, TeamsEmailMismatchError):
        return "Email verification failed. The requested user does not match your Teams identity."
    if isinstance(exc, TeamsUserNoAccessError):
        return exc.message
    return str(exc)


async def _deliver_reply(activity: dict, reply: dict) -> None:
    """Send reply via Bot Framework connector (Web Chat / Teams do not read HTTP body)."""
    await send_activity(activity, reply)


async def _handle_message(activity: dict) -> dict:
    text = (activity.get("text") or "").strip()
    if not text:
        reply = _error_activity(activity, "Please send a message.")
        await _deliver_reply(activity, reply)
        return reply

    # Fast-path greeting replies to satisfy Teams validation and avoid model latency.
    if _is_greeting(text):
        reply = _error_activity(
            activity,
            "Hello. I am Agent5i. Ask me anything, or use /new to start a fresh session.",
        )
        await _deliver_reply(activity, reply)
        return reply

    user = await sync_to_async(resolve_user_from_activity, thread_sensitive=True)(activity)
    session_id = get_session_id(activity)
    command = text.lower().split()[0] if text else ""

    if command == "/new":
        session_id = reset_session(activity)
        reply = _error_activity(
            activity,
            f"Started a new conversation (session `{session_id[:24]}...`).",
        )
        await _deliver_reply(activity, reply)
        return reply

    if command == "/history":
        history_text = await sync_to_async(format_session_history, thread_sensitive=True)(user, session_id)
        reply = _error_activity(activity, history_text)
        await _deliver_reply(activity, reply)
        return reply

    model = activity.get("model") or DEFAULT_MODEL
    result = await run_teams_turn(
        user=user,
        message=text,
        session_id=session_id,
        model=model,
        activity=activity,
    )

    reply = build_reply_activity(activity, result)
    await _deliver_reply(activity, reply)

    extra_parts = build_extra_message_parts(result)
    for part in extra_parts:
        await send_message(activity, part)

    return reply


async def _process_activity(activity: dict) -> JsonResponse:
    activity_type = activity.get("type", "")

    if activity_type in ("conversationUpdate", "installationUpdate"):
        if _should_send_welcome(activity):
            await _deliver_reply(activity, _welcome_activity(activity))
        return JsonResponse({}, status=200)

    if activity_type in ("invoke", "event"):
        return JsonResponse({}, status=200)

    if activity_type != "message":
        return JsonResponse({}, status=200)

    # Idempotency check: skip if already processed
    activity_id = activity.get("id")
    if not _mark_activity_processed(activity_id):
        return JsonResponse({"status": "already_processed"}, status=200)

    try:
        reply = await _handle_message(activity)
        return JsonResponse({}, status=200)
    except TeamsBotError as exc:
        logger.warning("Teams bot user error: %s", exc)
        await _deliver_reply(activity, _error_activity(activity, _user_facing_error(exc)))
        return JsonResponse({}, status=200)
    except Exception:
        logger.exception("Teams bot unhandled error")
        await _deliver_reply(
            activity,
            _error_activity(activity, "Something went wrong. Please try again later."),
        )
        return JsonResponse({}, status=200)


@method_decorator(csrf_exempt, name="dispatch")
class TeamsMessagingView(View):
    """Bot Framework messaging endpoint: POST /api/teams/messages."""

    def post(self, request):
        if not _teams_enabled():
            return JsonResponse({"error": "Teams bot is disabled."}, status=503)

        try:
            validate_bot_framework_token(request.headers.get("Authorization"))
        except BotFrameworkAuthError as exc:
            return JsonResponse({"error": str(exc)}, status=401)

        try:
            activity = json.loads(request.body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"error": "Invalid JSON body."}, status=400)

        if not isinstance(activity, dict):
            return JsonResponse({"error": "Activity must be a JSON object."}, status=400)

        return async_to_sync(_process_activity)(activity)
