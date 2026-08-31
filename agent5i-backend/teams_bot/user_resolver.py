"""Resolve Agent5i users from Teams activities via user_email_id."""

from __future__ import annotations

import logging

from django.conf import settings
from django.contrib.auth.models import User

from administration.permissions import check_user_execution_quota
from teams_bot.exceptions import (
    TeamsEmailMismatchError,
    TeamsUserNoAccessError,
    TeamsUserNotProvisionedError,
)

logger = logging.getLogger(__name__)


def normalize_email(email: str) -> str:
    return email.strip().lower()


def _sender_email(activity: dict) -> str | None:
    from_data = activity.get("from") or {}
    email = from_data.get("email") or from_data.get("userPrincipalName")
    if email:
        return normalize_email(email)
    return None


def _is_webchat_channel(activity: dict) -> bool:
    """Check if the activity is from Web Chat (not Teams)."""
    return activity.get("channelId") == "webchat"


def _get_webchat_test_email() -> str | None:
    """Get the configured test email for Web Chat testing."""
    return getattr(settings, "TEAMS_WEBCHAT_TEST_EMAIL", None)


def extract_user_email_id(activity: dict) -> str | None:
    """Extract user_email_id from activity payload (priority order)."""
    # Explicit top-level field (custom adapter / channelData)
    if activity.get("user_email_id"):
        return normalize_email(activity["user_email_id"])

    channel_data = activity.get("channelData") or {}
    if isinstance(channel_data, dict) and channel_data.get("user_email_id"):
        return normalize_email(channel_data["user_email_id"])

    value = activity.get("value")
    if isinstance(value, dict) and value.get("user_email_id"):
        return normalize_email(value["user_email_id"])

    sender_email = _sender_email(activity)
    if sender_email:
        return sender_email

    # Fallback for Web Chat testing: use configured test email
    if _is_webchat_channel(activity):
        test_email = _get_webchat_test_email()
        if test_email:
            logger.info("Web Chat channel: using test email %s", test_email)
            return normalize_email(test_email)

    return None


def resolve_user_from_activity(activity: dict) -> User:
    """
    Resolve an Agent5i User from a Bot Framework activity.

    Raises TeamsUserNotProvisioned, TeamsEmailMismatch, or TeamsUserNoAccess.
    """
    email = extract_user_email_id(activity)
    if not email:
        raise TeamsUserNoAccessError(
            "Could not determine your email. Ensure user_email_id is set or "
            "your Teams profile includes an email address."
        )

    sender = _sender_email(activity)
    if sender and sender != email:
        raise TeamsEmailMismatchError(email, sender)

    try:
        user = User.objects.get(email__iexact=email, is_active=True)
    except User.DoesNotExist:
        raise TeamsUserNotProvisionedError(email) from None

    quota_message = check_user_execution_quota(user)
    if quota_message:
        raise TeamsUserNoAccessError(quota_message)

    return user
