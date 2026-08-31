"""Outbound Bot Framework connector calls (typing indicators, etc.)."""

from __future__ import annotations

import logging
import time
from typing import Any

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

TOKEN_SCOPE = "https://api.botframework.com/.default"
_MULTI_TENANT_TOKEN_URL = "https://login.microsoftonline.com/botframework.com/oauth2/v2.0/token"
_TOKEN_CACHE: dict[str, Any] = {"token": None, "expires_at": 0.0, "tenant_key": None}


class ConnectorAuthError(RuntimeError):
    """Failed to obtain a Bot Framework connector token."""


def _app_credentials() -> tuple[str, str]:
    app_id = getattr(settings, "MICROSOFT_APP_ID", "") or ""
    app_password = getattr(settings, "MICROSOFT_APP_PASSWORD", "") or ""
    if not app_id or not app_password:
        raise ConnectorAuthError("MICROSOFT_APP_ID and MICROSOFT_APP_PASSWORD are required.")
    return app_id, app_password


def _token_url() -> str:
    tenant_id = (getattr(settings, "MICROSOFT_APP_TENANT_ID", "") or "").strip()
    if tenant_id:
        return f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    return _MULTI_TENANT_TOKEN_URL


def _get_connector_token() -> str:
    now = time.time()
    tenant_key = _token_url()
    if (
        _TOKEN_CACHE["token"]
        and _TOKEN_CACHE["tenant_key"] == tenant_key
        and now < _TOKEN_CACHE["expires_at"] - 60
    ):
        return _TOKEN_CACHE["token"]

    app_id, app_password = _app_credentials()
    resp = httpx.post(
        tenant_key,
        data={
            "grant_type": "client_credentials",
            "client_id": app_id,
            "client_secret": app_password,
            "scope": TOKEN_SCOPE,
        },
        timeout=30.0,
    )
    if resp.status_code >= 400:
        detail = resp.text[:500]
        hint = (
            "Set MICROSOFT_APP_TENANT_ID to your Azure AD tenant ID "
            "(single-tenant bots cannot use botframework.com)."
            if tenant_key == _MULTI_TENANT_TOKEN_URL
            else "Verify MICROSOFT_APP_ID, MICROSOFT_APP_PASSWORD, and MICROSOFT_APP_TENANT_ID."
        )
        logger.error("Bot Framework token request failed: %s %s", resp.status_code, detail)
        raise ConnectorAuthError(f"Bot Framework authentication failed. {hint}")

    data = resp.json()
    _TOKEN_CACHE["token"] = data["access_token"]
    _TOKEN_CACHE["expires_at"] = now + int(data.get("expires_in", 3600))
    _TOKEN_CACHE["tenant_key"] = tenant_key
    return _TOKEN_CACHE["token"]


async def send_activity(inbound: dict, reply: dict) -> None:
    """Post a Bot Framework activity to the conversation (required for Web Chat / Teams)."""
    service_url = (inbound.get("serviceUrl") or "").rstrip("/")
    conversation_id = (inbound.get("conversation") or {}).get("id")
    if not service_url or not conversation_id:
        logger.warning("Cannot send activity: missing serviceUrl or conversation.id")
        return

    try:
        token = _get_connector_token()
    except ConnectorAuthError:
        logger.exception("Cannot send Teams reply: connector authentication failed")
        return

    url = f"{service_url}/v3/conversations/{conversation_id}/activities"
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            url,
            json=reply,
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code >= 400:
            logger.warning("Send activity failed: %s %s", resp.status_code, resp.text[:200])


async def send_message(activity: dict, text: str, attachments: list | None = None) -> None:
    """Send a follow-up text message to the Teams conversation."""
    payload: dict = {
        "type": "message",
        "text": text,
        "from": activity.get("recipient"),
        "conversation": activity.get("conversation"),
        "recipient": activity.get("from"),
        "channelId": activity.get("channelId", "msteams"),
    }
    if attachments:
        payload["attachments"] = attachments
    await send_activity(activity, payload)


async def send_typing_indicator(activity: dict) -> None:
    """Send a typing indicator for the current conversation."""
    service_url = (activity.get("serviceUrl") or "").rstrip("/")
    conversation_id = (activity.get("conversation") or {}).get("id")
    if not service_url or not conversation_id:
        return

    try:
        token = _get_connector_token()
    except ConnectorAuthError:
        return

    url = f"{service_url}/v3/conversations/{conversation_id}/activities"
    payload = {
        "type": "typing",
        "from": activity.get("recipient"),
        "conversation": activity.get("conversation"),
        "recipient": activity.get("from"),
        "channelId": activity.get("channelId", "msteams"),
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        if resp.status_code >= 400:
            logger.warning("Typing indicator failed: %s %s", resp.status_code, resp.text[:200])
