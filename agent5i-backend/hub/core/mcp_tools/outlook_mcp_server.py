"""
outlook_mcp_server.py — MCP server for Outlook email operations via Microsoft Graph API.

Tools:
    - read_outlook_emails   : Read emails with fully configurable filters
    - create_outlook_draft  : Create a new draft (does not send)
    - update_outlook_draft  : Update an existing draft by ID

Credentials are read via the Django ORM (tools.models.OutlookCredential, which
maps to the tools_outlookcredential table in the `default` database).
Token refresh is handled transparently before every API call.

Required environment variables:
    OUTLOOK_CLIENT_ID
    OUTLOOK_CLIENT_SECRET
    OUTLOOK_TENANT_ID         Azure AD tenant ID (Entra ID → Overview → Tenant ID).
                               Required because this app registration is single-tenant,
                               which does not support the /common OAuth endpoint.
"""

import logging
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from email.utils import parseaddr

import django
import requests
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

# Bootstrap Django so the ORM (tools.models.OutlookCredential) is usable from
# this standalone stdio server process. Mirrors the pattern in email_server.py.
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from asgiref.sync import sync_to_async
from django.db import DatabaseError, transaction
from tools.models import OutlookCredential

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

mcp = FastMCP("Outlook Operations")

GRAPH_BASE = "https://graph.microsoft.com/v1.0"

# Use tenant-specific token endpoint for single-tenant app registrations.
OUTLOOK_TENANT_ID = os.environ.get("OUTLOOK_TENANT_ID")
if not OUTLOOK_TENANT_ID:
    raise RuntimeError(
        "OUTLOOK_TENANT_ID environment variable must be set to your Azure AD "
        "tenant ID (Entra ID → Overview → Tenant ID). The /common endpoint "
        "does not work for single-tenant app registrations."
    )
TOKEN_URL = f"https://login.microsoftonline.com/{OUTLOOK_TENANT_ID}/oauth2/v2.0/token"

# Refresh if token expires within this buffer.
TOKEN_EXPIRY_BUFFER = 60

# Graph fields fetched for each message.
BASE_SELECT_FIELDS = [
    "id", "subject", "from", "toRecipients", "ccRecipients", "bccRecipients",
    "receivedDateTime", "sentDateTime", "isRead", "isDraft", "hasAttachments",
    "importance", "bodyPreview", "conversationId", "internetMessageId", "webLink",
]

# Well-known folder aliases.
WELL_KNOWN_FOLDERS: Dict[str, str] = {
    "inbox":         "inbox",
    "sent":          "sentitems",
    "sent items":    "sentitems",
    "sentitems":     "sentitems",
    "drafts":        "drafts",
    "deleted":       "deleteditems",
    "deleted items": "deleteditems",
    "deleteditems":  "deleteditems",
    "junk":          "junkemail",
    "junk email":    "junkemail",
    "junkemail":     "junkemail",
    "archive":       "archive",
}

def fetch_and_refresh_token(user_id: str) -> str:
    """
    Fetch Outlook credentials for a user.
    Refreshes only when token is near expiry.
    Uses select_for_update() to avoid concurrent refresh-token races.

    This is a synchronous function (Django ORM). Call it from async MCP tools
    via ``sync_to_async`` so the ORM does not run inside the event loop.

    Raises:
        ValueError:       No Outlook account connected for this user.
        PermissionError:  Token refresh was rejected (account revoked / disconnected).
        RuntimeError:     DB error, missing OAuth env vars, or network failure.
    """
    try:
        # Hold a row lock across the refresh so two concurrent callers can't
        # both refresh and clobber each other's rotated refresh token.
        with transaction.atomic():
            cred = (
                OutlookCredential.objects
                .select_for_update()
                .filter(user_id=int(user_id))
                .order_by("-updated_at", "-id")
                .first()
            )

            if cred is None:
                raise ValueError(
                    f"No Outlook account connected for user {user_id}. "
                    "Please connect your Outlook account before using this tool."
                )

            expires_at = cred.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)

            now_utc = datetime.now(tz=timezone.utc)
            token_still_valid = now_utc < (expires_at - timedelta(seconds=TOKEN_EXPIRY_BUFFER))

            if token_still_valid and cred.access_token:
                return cred.access_token

            logger.info("Refreshing Outlook token for user %s", user_id)

            client_id     = os.environ.get("OUTLOOK_CLIENT_ID")
            client_secret = os.environ.get("OUTLOOK_CLIENT_SECRET")
            if not client_id or not client_secret:
                raise RuntimeError(
                    "OUTLOOK_CLIENT_ID and OUTLOOK_CLIENT_SECRET must be set "
                    "as environment variables."
                )
            if not cred.refresh_token:
                if token_still_valid and cred.access_token:
                    logger.info(
                        "No refresh token for user %s; using still-valid stored access token",
                        user_id,
                    )
                    return cred.access_token
                raise PermissionError(
                    "No refresh token is available for this Outlook connection. "
                    "Please reconnect your Outlook account."
                )

            resp = requests.post(
                TOKEN_URL,
                data={
                    "client_id":     client_id,
                    "client_secret": client_secret,
                    "refresh_token": cred.refresh_token,
                    "grant_type":    "refresh_token",
                },
                timeout=15,
            )

            if not resp.ok:
                logger.error(
                    "Token refresh failed for user %s: %s", user_id, resp.text
                )
                raise PermissionError(
                    "Your Outlook connection has expired or been revoked. "
                    "Please reconnect your Outlook account."
                )

            tokens            = resp.json()
            new_access_token  = tokens.get("access_token")
            if not new_access_token:
                raise PermissionError(
                    "Outlook token refresh returned an invalid response. "
                    "Please reconnect your Outlook account."
                )
            new_refresh_token = tokens.get("refresh_token", cred.refresh_token)
            try:
                expires_in = int(tokens.get("expires_in", 3599))
            except (TypeError, ValueError):
                expires_in = 3599
            new_expires_at    = datetime.now(tz=timezone.utc) + timedelta(seconds=expires_in)

            cred.access_token  = new_access_token
            cred.refresh_token = new_refresh_token
            cred.expires_at    = new_expires_at
            cred.save(
                update_fields=[
                    "access_token", "refresh_token", "expires_at", "updated_at",
                ]
            )

            logger.info("Successfully refreshed Outlook token for user %s", user_id)
            return new_access_token

    except (ValueError, PermissionError, RuntimeError):
        raise  # Re-raise domain errors as-is
    except DatabaseError as exc:
        raise RuntimeError(
            f"Database error while fetching Outlook credentials: {exc}"
        ) from exc

def _raise_for_graph_error(response: requests.Response) -> None:
    """
    Inspects a Graph API response and raises a typed exception for any failure.

    Raises:
        PermissionError:  401 / 403 — authentication or authorization failure.
        ValueError:       404 — resource not found.
        RuntimeError:     429 rate limit, or any other HTTP error.
    """
    if response.ok:
        return

    try:
        err   = response.json().get("error", {})
        code  = err.get("code", "")
        msg   = err.get("message", response.text)
    except Exception:
        code, msg = "", response.text

    status = response.status_code

    if status == 401:
        raise PermissionError(
            f"Outlook authentication failed — token may be invalid or expired. "
            f"[{code}] {msg}"
        )
    if status == 403:
        raise PermissionError(
            f"Permission denied by Outlook. The required scope may not be granted. "
            f"[{code}] {msg}"
        )
    if status == 404:
        raise ValueError(
            f"Outlook resource not found. [{code}] {msg}"
        )
    if status == 429:
        raise RuntimeError(
            "Outlook API rate limit exceeded. Please wait a moment and retry."
        )
    raise RuntimeError(
        f"Outlook Graph API error (HTTP {status}): [{code}] {msg}"
    )


def _graph_get(
    endpoint: str,
    access_token: str,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    resp = requests.get(
        f"{GRAPH_BASE}{endpoint}",
        headers={"Authorization": f"Bearer {access_token}"},
        params=params,
        timeout=20,
    )
    _raise_for_graph_error(resp)
    return resp.json()


def _graph_post(
    endpoint: str,
    access_token: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    resp = requests.post(
        f"{GRAPH_BASE}{endpoint}",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type":  "application/json",
        },
        json=payload,
        timeout=20,
    )
    _raise_for_graph_error(resp)
    return resp.json()


def _graph_patch(
    endpoint: str,
    access_token: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    resp = requests.patch(
        f"{GRAPH_BASE}{endpoint}",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type":  "application/json",
        },
        json=payload,
        timeout=20,
    )
    _raise_for_graph_error(resp)
    if resp.status_code == 204 or not resp.content:
        return {}
    try:
        return resp.json()
    except ValueError:
        return {}

def _resolve_folder_id(folder_name: str, access_token: str) -> str:
    """
    Converts a human-readable folder name to its Graph API folder ID.
    Well-known names (Inbox, Drafts, Sent Items, etc.) are passed directly.
    Custom folder names are resolved by listing all mailFolders.

    Raises:
        ValueError: If the folder cannot be found.
    """
    canonical = WELL_KNOWN_FOLDERS.get(folder_name.strip().lower())
    if canonical:
        return canonical

    data    = _graph_get("/me/mailFolders?$top=100", access_token)
    folders = data.get("value", [])

    for folder in folders:
        if folder.get("displayName", "").lower() == folder_name.strip().lower():
            return folder["id"]

    available = [f["displayName"] for f in folders]
    raise ValueError(
        f"Outlook folder '{folder_name}' not found. "
        f"Available folders: {available}"
    )


def _build_recipients(emails: List[str]) -> List[Dict[str, Any]]:
    """Converts a flat list of email strings to Graph API recipient objects."""
    return [
        {"emailAddress": {"address": addr.strip()}}
        for addr in emails
        if addr.strip()
    ]


def _escape_odata_string(value: str) -> str:
    return value.replace("'", "''")


def _validate_sender_email(sender_email: str) -> str:
    parsed_email = parseaddr(sender_email.strip())[1]
    if not parsed_email or '@' not in parsed_email:
        raise ValueError("sender_email must be a valid email address.")
    return parsed_email


def _validate_iso_datetime_filter(value: str, field_name: str) -> str:
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{field_name} cannot be empty.")

    if not re.fullmatch(r"[0-9T:+\-.Z]+", normalized):
        raise ValueError(f"{field_name} must be ISO 8601 date/datetime.")

    parse_value = normalized.replace('Z', '+00:00') if normalized.endswith('Z') else normalized
    try:
        datetime.fromisoformat(parse_value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be ISO 8601 date/datetime.") from exc

    return normalized


def _clean_email(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Maps a raw Graph API message object to a flat, agent-friendly dict.
    All fields are always present (None when absent in the API response).
    """
    sender_obj = raw.get("from", {}).get("emailAddress", {})

    def map_recipients(key: str) -> List[Dict[str, str]]:
        return [
            {
                "name":  r.get("emailAddress", {}).get("name", ""),
                "email": r.get("emailAddress", {}).get("address", ""),
            }
            for r in (raw.get(key) or [])
        ]

    return {
        "id":                  raw.get("id"),
        "subject":             raw.get("subject") or "(No Subject)",
        "sender": {
            "name":  sender_obj.get("name", ""),
            "email": sender_obj.get("address", ""),
        },
        "to":                  map_recipients("toRecipients"),
        "cc":                  map_recipients("ccRecipients"),
        "bcc":                 map_recipients("bccRecipients"),
        "received_at":         raw.get("receivedDateTime"),
        "sent_at":             raw.get("sentDateTime"),
        "is_read":             raw.get("isRead", False),
        "is_draft":            raw.get("isDraft", False),
        "has_attachments":     raw.get("hasAttachments", False),
        "importance":          raw.get("importance", "normal"),
        "body_preview":        raw.get("bodyPreview", ""),
        "body":                raw.get("body", {}).get("content"),
        "body_type":           raw.get("body", {}).get("contentType"),
        "conversation_id":     raw.get("conversationId"),
        "internet_message_id": raw.get("internetMessageId"),
        "web_link":            raw.get("webLink"),
    }

@mcp.tool()
async def read_outlook_emails(
    user_id: str,
    folder_name: Optional[str] = "Inbox",
    sender_email: Optional[str] = None,
    subject_contains: Optional[str] = None,
    unread_only: Optional[bool] = None,
    has_attachments: Optional[bool] = None,
    since_date: Optional[str] = None,
    before_date: Optional[str] = None,
    max_results: Optional[int] = 10,
    include_body: Optional[bool] = True,
) -> Dict[str, Any]:
    """
    Read emails from a folder with optional filters.
    Returns standardized message objects.
    """
    try:
        access_token = await sync_to_async(fetch_and_refresh_token, thread_sensitive=True)(user_id)
        max_results  = min(max(1, max_results or 10), 50)
        folder_id    = _resolve_folder_id(folder_name or "Inbox", access_token)

        filters: List[str] = []

        if unread_only is True:
            filters.append("isRead eq false")
        if has_attachments is True:
            filters.append("hasAttachments eq true")
        if since_date:
            safe_since_date = _validate_iso_datetime_filter(since_date, "since_date")
            filters.append(f"receivedDateTime ge {safe_since_date}")
        if before_date:
            safe_before_date = _validate_iso_datetime_filter(before_date, "before_date")
            filters.append(f"receivedDateTime le {safe_before_date}")
        if sender_email:
            safe_sender_email = _escape_odata_string(_validate_sender_email(sender_email))
            filters.append(
                f"from/emailAddress/address eq '{safe_sender_email}'"
            )
        if subject_contains:
            escaped = subject_contains.replace("'", "''")
            filters.append(f"contains(subject, '{escaped}')")

        select = list(BASE_SELECT_FIELDS)
        if include_body:
            select.append("body")

        params: Dict[str, Any] = {
            "$top":     max_results,
            "$orderby": "receivedDateTime desc",
            "$select":  ",".join(select),
        }
        if filters:
            params["$filter"] = " and ".join(filters)

        data   = _graph_get(f"/me/mailFolders/{folder_id}/messages", access_token, params)
        emails = [_clean_email(msg) for msg in data.get("value", [])]

        return {
            "success":        True,
            "folder":         folder_name,
            "total_returned": len(emails),
            "emails":         emails,
        }

    except (ValueError, PermissionError, RuntimeError) as exc:
        return {"success": False, "error": str(exc)}
    except requests.exceptions.Timeout:
        return {"success": False, "error": "Request to Outlook timed out. Please retry."}
    except requests.exceptions.ConnectionError:
        return {"success": False, "error": "Could not reach Outlook. Check network connectivity."}
    except Exception as exc:
        logger.exception("Unexpected error in read_outlook_emails for user %s", user_id)
        return {"success": False, "error": f"Unexpected error: {exc}"}


@mcp.tool()
async def create_outlook_draft(
    user_id: str,
    subject: str,
    body: str,
    to: List[str],
    cc: Optional[List[str]] = None,
    bcc: Optional[List[str]] = None,
    body_type: Optional[str] = "HTML",
    importance: Optional[str] = "normal",
) -> Dict[str, Any]:
    """
    Create a draft email. Does not send.
    """
    try:
        if not subject or not subject.strip():
            raise ValueError("subject cannot be empty.")
        if not body:
            raise ValueError("body cannot be empty.")
        if not to:
            raise ValueError("At least one recipient address is required in 'to'.")
        if body_type not in ("HTML", "Text"):
            raise ValueError("body_type must be 'HTML' or 'Text'.")
        if importance not in ("low", "normal", "high"):
            raise ValueError("importance must be 'low', 'normal', or 'high'.")

        access_token = await sync_to_async(fetch_and_refresh_token, thread_sensitive=True)(user_id)

        payload: Dict[str, Any] = {
            "subject":      subject.strip(),
            "importance":   importance,
            "body": {
                "contentType": body_type,
                "content":     body,
            },
            "toRecipients": _build_recipients(to),
        }
        if cc:
            payload["ccRecipients"]  = _build_recipients(cc)
        if bcc:
            payload["bccRecipients"] = _build_recipients(bcc)

        raw_draft = _graph_post("/me/messages", access_token, payload)

        return {
            "success": True,
            "message": "Draft created successfully.",
            "draft":   _clean_email(raw_draft),
        }

    except (ValueError, PermissionError, RuntimeError) as exc:
        return {"success": False, "error": str(exc)}
    except requests.exceptions.Timeout:
        return {"success": False, "error": "Request to Outlook timed out. Please retry."}
    except requests.exceptions.ConnectionError:
        return {"success": False, "error": "Could not reach Outlook. Check network connectivity."}
    except Exception as exc:
        logger.exception("Unexpected error in create_outlook_draft for user %s", user_id)
        return {"success": False, "error": f"Unexpected error: {exc}"}


@mcp.tool()
async def update_outlook_draft(
    user_id: str,
    draft_id: str,
    subject: Optional[str] = None,
    body: Optional[str] = None,
    to: Optional[List[str]] = None,
    cc: Optional[List[str]] = None,
    bcc: Optional[List[str]] = None,
    body_type: Optional[str] = None,
    importance: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Update a draft email. Only provided fields are changed.
    """
    try:
        if not draft_id or not draft_id.strip():
            raise ValueError("draft_id is required.")

        if importance is not None and importance not in ("low", "normal", "high"):
            raise ValueError("importance must be 'low', 'normal', or 'high'.")

        if body_type is not None and body_type not in ("HTML", "Text"):
            raise ValueError("body_type must be 'HTML' or 'Text'.")

        if not any(
            v is not None for v in [subject, body, to, cc, bcc, importance]
        ):
            raise ValueError(
                "At least one field must be provided to update the draft."
            )

        access_token = await sync_to_async(fetch_and_refresh_token, thread_sensitive=True)(user_id)

        payload: Dict[str, Any] = {}

        if subject is not None:
            payload["subject"] = subject.strip()

        if importance is not None:
            payload["importance"] = importance

        if body is not None:
            payload["body"] = {
                "contentType": body_type or "HTML",
                "content":     body,
            }

        if to is not None:
            payload["toRecipients"] = _build_recipients(to)
        if cc is not None:
            payload["ccRecipients"] = _build_recipients(cc)
        if bcc is not None:
            payload["bccRecipients"] = _build_recipients(bcc)

        raw_draft = _graph_patch(
            f"/me/messages/{draft_id.strip()}", access_token, payload
        )

        if not raw_draft:
            params = {"$select": ",".join(BASE_SELECT_FIELDS + ["body"])}
            raw_draft = _graph_get(
                f"/me/messages/{draft_id.strip()}",
                access_token,
                params,
            )

        return {
            "success": True,
            "message": "Draft updated successfully.",
            "draft":   _clean_email(raw_draft),
        }

    except (ValueError, PermissionError, RuntimeError) as exc:
        return {"success": False, "error": str(exc)}
    except requests.exceptions.Timeout:
        return {"success": False, "error": "Request to Outlook timed out. Please retry."}
    except requests.exceptions.ConnectionError:
        return {"success": False, "error": "Could not reach Outlook. Check network connectivity."}
    except Exception as exc:
        logger.exception("Unexpected error in update_outlook_draft for user %s", user_id)
        return {"success": False, "error": f"Unexpected error: {exc}"}


if __name__ == "__main__":
    mcp.run(transport="stdio")