"""
Tool for fetching Teams meeting recordings for a specific user.

This implementation follows the OneDrive Graph logic used by the Teams
recordings MCP server:
  - app-only token via client credentials
  - list files from /users/{user}/drive/root:/Recordings:/children
  - retry on throttling/transient failures
  - optional date filtering on createdDateTime

This checks whether recordings were saved to cloud storage, not whether a
meeting was recorded in every possible path.
"""

import logging
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Type

import requests
from requests.adapters import HTTPAdapter
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
RECORDINGS_FOLDER = "Recordings"

MAX_RETRIES = 3
DEFAULT_RETRY_AFTER = 5
TOKEN_EXPIRY_BUFFER = 60
DEFAULT_MAX_WORKERS = 16
DEFAULT_FILE_EXTENSIONS = [".mp4"]

_token_cache: Dict[str, Dict[str, Any]] = {}
_token_lock = threading.Lock()

_session: Optional[requests.Session] = None
_session_lock = threading.Lock()


def _get_session(max_workers: int) -> requests.Session:
    """Reuse one pooled Session process-wide to avoid repeated TLS handshakes."""
    global _session
    if _session is None:
        with _session_lock:
            if _session is None:
                s = requests.Session()
                adapter = HTTPAdapter(
                    pool_connections=max_workers,
                    pool_maxsize=max_workers,
                    max_retries=0,
                )
                s.mount("https://", adapter)
                s.mount("http://", adapter)
                _session = s
    return _session


class GetTeamsRecordingsByUserInput(BaseModel):
    """Input schema for getting Teams recordings by user."""

    tenant_id: str = Field(description="Azure AD tenant ID (Entra ID tenant ID)")
    client_id: str = Field(description="Azure AD application client ID")
    client_secret: str = Field(description="Azure AD application client secret")
    user_email: str = Field(description="User email/UPN (for example jane@contoso.com)")
    since_date: Optional[str] = Field(
        default=None,
        description="ISO 8601 start date. Defaults to 7 days before before_date.",
    )
    before_date: Optional[str] = Field(
        default=None,
        description="ISO 8601 end date. Defaults to now.",
    )
    max_results: Optional[int] = Field(
        default=100,
        description="Cap on recordings returned (1-500).",
    )
    max_workers: Optional[int] = Field(
        default=DEFAULT_MAX_WORKERS,
        description="HTTP connection pool size and retry worker cap (1-32).",
    )
    file_extensions: Optional[List[str]] = Field(
        default=None,
        description="Recording file extensions, defaults to ['.mp4'].",
    )


class GetTeamsRecordingsByUserTool(BaseTool):
    """Tool for fetching Teams cloud recording files for a user."""

    name: str = "GetTeamsRecordingsByUserTool"
    description: str = (
        "Get Teams meeting recording files stored in a user's OneDrive Recordings folder, "
        "with optional date filtering"
    )
    args_schema: Type[BaseModel] = GetTeamsRecordingsByUserInput

    # ------------------------------------------------------------------ #
    #  Auth                                                              #
    # ------------------------------------------------------------------ #
    def _get_token(self, tenant_id: str, client_id: str, client_secret: str, force: bool = False) -> str:
        """Acquire and cache an app-only Graph token."""
        cache_key = f"{tenant_id}:{GRAPH_SCOPE}"
        now_utc = datetime.now(tz=timezone.utc)

        if not force:
            with _token_lock:
                cached = _token_cache.get(cache_key)
                if cached and now_utc < (cached["expires_at"] - timedelta(seconds=TOKEN_EXPIRY_BUFFER)):
                    return cached["access_token"]

        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        try:
            resp = requests.post(
                token_url,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "scope": GRAPH_SCOPE,
                    "grant_type": "client_credentials",
                },
                timeout=15,
            )
        except requests.exceptions.RequestException as exc:
            raise RuntimeError(f"Network error while acquiring Graph token: {exc}")

        if not resp.ok:
            logger.error("Graph token acquisition failed: %s", resp.text)
            raise PermissionError(
                "Failed to acquire an application token from Azure AD. Verify tenant_id, "
                "client_id, client_secret, and Graph admin consent."
            )

        tokens = resp.json()
        access_token = tokens.get("access_token")
        if not access_token:
            raise PermissionError("Azure AD returned no access_token.")

        try:
            expires_in = int(tokens.get("expires_in", 3599))
        except (TypeError, ValueError):
            expires_in = 3599

        with _token_lock:
            _token_cache[cache_key] = {
                "access_token": access_token,
                "expires_at": datetime.now(tz=timezone.utc) + timedelta(seconds=expires_in),
            }
        return access_token

    # ------------------------------------------------------------------ #
    #  Graph HTTP                                                        #
    # ------------------------------------------------------------------ #
    def _raise_for_graph_error(self, response: requests.Response) -> None:
        """Raise typed exceptions for Graph failures."""
        if response.ok:
            return

        try:
            err = response.json().get("error", {})
            code = err.get("code", "") if isinstance(err, dict) else str(err)
            msg = err.get("message", response.text) if isinstance(err, dict) else response.text
        except Exception:
            code, msg = "", response.text

        status = response.status_code
        if status == 401:
            raise PermissionError(
                f"Graph authentication failed. Token may be invalid or expired. [{code}] {msg}"
            )
        if status == 403:
            raise PermissionError(
                "Permission denied by Graph. Ensure app permissions such as Files.Read.All "
                "and User.Read.All are granted and admin-consented. "
                f"[{code}] {msg}"
            )
        if status == 404:
            raise ValueError(f"Graph resource not found. [{code}] {msg}")
        if status == 429:
            raise RuntimeError("Graph API rate limit exceeded. Please retry shortly.")
        raise RuntimeError(f"Graph API error (HTTP {status}): [{code}] {msg}")

    def _graph_get(
        self,
        endpoint: str,
        creds: Dict[str, str],
        params: Optional[Dict[str, Any]] = None,
        max_workers: int = DEFAULT_MAX_WORKERS,
    ) -> Dict[str, Any]:
        """GET a Graph endpoint with 401 refresh and 429/503 retry."""
        session = _get_session(max_workers)
        token = self._get_token(creds["tenant_id"], creds["client_id"], creds["client_secret"])
        url = endpoint if endpoint.startswith("http") else f"{GRAPH_BASE}{endpoint}"

        resp = None
        for attempt in range(MAX_RETRIES + 1):
            resp = session.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                params=params,
                timeout=30,
            )
            if resp.status_code == 401 and attempt < MAX_RETRIES:
                token = self._get_token(
                    creds["tenant_id"],
                    creds["client_id"],
                    creds["client_secret"],
                    force=True,
                )
                continue
            if resp.status_code in (429, 503) and attempt < MAX_RETRIES:
                wait = self._coerce_int(
                    resp.headers.get("Retry-After"),
                    default=DEFAULT_RETRY_AFTER,
                    field_name="Retry-After",
                    minimum=1,
                )
                logger.warning("Graph throttled request (HTTP %s), retrying in %ss", resp.status_code, wait)
                time.sleep(wait)
                continue
            self._raise_for_graph_error(resp)
            return resp.json()

        self._raise_for_graph_error(resp)
        return {}

    def _graph_get_all(
        self,
        endpoint: str,
        creds: Dict[str, str],
        params: Optional[Dict[str, Any]] = None,
        cap: Optional[int] = None,
        max_workers: int = DEFAULT_MAX_WORKERS,
    ) -> List[Dict[str, Any]]:
        """Follow @odata.nextLink and collect value items up to cap."""
        items: List[Dict[str, Any]] = []
        data = self._graph_get(endpoint, creds, params=params, max_workers=max_workers)

        while True:
            items.extend(data.get("value", []))
            if cap is not None and len(items) >= cap:
                return items[:cap]

            next_link = data.get("@odata.nextLink")
            if not next_link:
                return items
            data = self._graph_get(next_link, creds, max_workers=max_workers)

    # ------------------------------------------------------------------ #
    #  Helpers                                                           #
    # ------------------------------------------------------------------ #
    def _coerce_int(
        self,
        value: Any,
        default: int,
        field_name: str,
        minimum: Optional[int] = None,
        maximum: Optional[int] = None,
    ) -> int:
        """Best-effort integer coercion with fallback defaults and clamping."""
        parsed = default

        if value is not None:
            try:
                if isinstance(value, str):
                    stripped = value.strip()
                    parsed = int(stripped) if stripped else default
                else:
                    parsed = int(value)
            except (TypeError, ValueError):
                logger.warning(
                    "Invalid %s value '%s'; using default %s",
                    field_name,
                    value,
                    default,
                )
                parsed = default

        # Preserve previous behavior where explicit 0 fell back to defaults.
        if parsed == 0:
            parsed = default

        if minimum is not None and parsed < minimum:
            parsed = minimum
        if maximum is not None and parsed > maximum:
            parsed = maximum
        return parsed

    def _parse_iso(self, value: Optional[str]) -> Optional[datetime]:
        if not value:
            return None
        v = value.strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(v)
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    def _parse_window_datetime(self, value: str, field_name: str) -> datetime:
        normalized = value.strip()
        if not normalized:
            raise ValueError(f"{field_name} cannot be empty.")

        lowered = normalized.lower()
        now_utc = datetime.now(tz=timezone.utc)
        if lowered == "now":
            return now_utc
        if lowered == "today":
            return now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
        if lowered == "yesterday":
            return (now_utc - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

        parse_value = normalized.replace("Z", "+00:00") if normalized.endswith("Z") else normalized
        try:
            dt = datetime.fromisoformat(parse_value)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            pass

        fallback_formats = [
            "%Y-%m-%d %I:%M:%S %p",
            "%Y-%m-%d %I:%M %p",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%I:%M:%S %p",
            "%I:%M %p",
            "%H:%M:%S",
            "%H:%M",
        ]
        for fmt in fallback_formats:
            try:
                parsed = datetime.strptime(normalized, fmt)
            except ValueError:
                continue

            if fmt.startswith("%Y"):
                return parsed.replace(tzinfo=timezone.utc)

            today = now_utc.date()
            return datetime(
                year=today.year,
                month=today.month,
                day=today.day,
                hour=parsed.hour,
                minute=parsed.minute,
                second=parsed.second,
                tzinfo=timezone.utc,
            )

        if re.fullmatch(r"\d{10}", normalized):
            return datetime.fromtimestamp(int(normalized), tz=timezone.utc)
        if re.fullmatch(r"\d{13}", normalized):
            return datetime.fromtimestamp(int(normalized) / 1000, tz=timezone.utc)

        raise ValueError(
            f"{field_name} must be a valid date/datetime. "
            "Accepted examples: ISO 8601, YYYY-MM-DD HH:MM[:SS], "
            "YYYY-MM-DD HH:MM[:SS] AM/PM, HH:MM[:SS] AM/PM, now, today, yesterday."
        )

    def _resolve_window(self, since_date: Optional[str], before_date: Optional[str]) -> tuple[datetime, datetime]:
        before = (
            self._parse_window_datetime(before_date, "before_date")
            if before_date
            else datetime.now(tz=timezone.utc)
        )
        since = (
            self._parse_window_datetime(since_date, "since_date")
            if since_date
            else before - timedelta(days=7)
        )
        if since >= before:
            raise ValueError("since_date must be earlier than before_date.")
        return since, before

    def _normalize_extensions(self, file_extensions: Optional[List[str]]) -> List[str]:
        source = file_extensions or DEFAULT_FILE_EXTENSIONS
        out: List[str] = []
        for ext in source:
            if not ext:
                continue
            lower = ext.lower()
            out.append(lower if lower.startswith(".") else f".{lower}")
        return out or DEFAULT_FILE_EXTENSIONS

    def _is_recording_file(self, item: Dict[str, Any], extensions: List[str]) -> bool:
        if "folder" in item:
            return False
        name = (item.get("name") or "").lower()
        return any(name.endswith(ext) for ext in extensions)

    def _clean_recording_item(self, raw: Dict[str, Any], user_key: str) -> Dict[str, Any]:
        """Keep richer file metadata and include legacy event aliases."""
        created_by = (raw.get("createdBy") or {}).get("user", {}) or {}
        video = raw.get("video") or {}
        duration_ms = video.get("duration")

        return {
            "id": raw.get("id"),
            "name": raw.get("name"),
            "size_bytes": raw.get("size"),
            "created_at": raw.get("createdDateTime"),
            "modified_at": raw.get("lastModifiedDateTime"),
            "created_by": {
                "name": created_by.get("displayName"),
                "email": created_by.get("email") or created_by.get("userPrincipalName"),
            },
            "duration_seconds": round(duration_ms / 1000) if isinstance(duration_ms, (int, float)) else None,
            "web_url": raw.get("webUrl"),
            "download_url": raw.get("@microsoft.graph.downloadUrl"),
            "parent_path": (raw.get("parentReference") or {}).get("path"),
            "owner": {"type": "onedrive", "user": user_key},
            "operation": "RecordingFilePresent",
            "occurred_at": raw.get("createdDateTime"),
            "actor_upn": user_key,
            "meeting_id": raw.get("id"),
            "meeting_type": None,
            "organizer_upn": user_key,
            "raw": raw,
        }

    def _build_error_response(
        self,
        error_message: str,
        error_type: str,
        extra_message: Optional[Dict[str, Any]] = None,
        extra_metainfo: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Return a consistent failure payload where message is always a dict."""
        message_payload: Dict[str, Any] = {
            "error": error_message,
            "error_type": error_type,
        }
        if extra_message:
            message_payload.update(extra_message)

        metainfo_payload: Dict[str, Any] = {
            "error": error_message,
            "error_type": error_type,
        }
        if extra_metainfo:
            metainfo_payload.update(extra_metainfo)

        return {
            "success": False,
            "message": message_payload,
            "metainfo": metainfo_payload,
        }

    def _is_blocked_site_error(self, exc: Exception) -> bool:
        """Detect Graph 423/notAllowed site-blocked responses that should be non-fatal."""
        text = str(exc).lower()
        return (
            ("http 423" in text and ("[notallowed]" in text or "blocked" in text))
            or "access to this site has been blocked" in text
        )

    def _filter_by_date(
        self,
        items: List[Dict[str, Any]],
        since: Optional[datetime],
        before: Optional[datetime],
    ) -> List[Dict[str, Any]]:
        if not since and not before:
            return items

        kept: List[Dict[str, Any]] = []
        for item in items:
            created = self._parse_iso(item.get("created_at"))
            if created is None:
                continue
            if since and created < since:
                continue
            if before and created > before:
                continue
            kept.append(item)
        return kept

    def _list_user_recordings(
        self,
        creds: Dict[str, str],
        user_key: str,
        file_extensions: List[str],
        since: Optional[datetime],
        before: Optional[datetime],
        max_workers: int,
    ) -> tuple[List[Dict[str, Any]], Optional[str]]:
        endpoint = f"/users/{user_key}/drive/root:/{RECORDINGS_FOLDER}:/children"
        try:
            raw_items = self._graph_get_all(
                endpoint,
                creds,
                params={"$top": 200},
                cap=1000,
                max_workers=max_workers,
            )
        except ValueError:
            return [], (
                f"No '{RECORDINGS_FOLDER}' folder found for this user "
                "(no cloud recordings, no OneDrive provision, or non-default folder name)."
            )
        except RuntimeError as exc:
            if self._is_blocked_site_error(exc):
                logger.warning(
                    "Graph returned a blocked-site response for user '%s'. Returning empty recordings list.",
                    user_key,
                )
                return [], str(exc)
            raise

        cleaned = [
            self._clean_recording_item(item, user_key)
            for item in raw_items
            if self._is_recording_file(item, file_extensions)
        ]
        cleaned = self._filter_by_date(cleaned, since, before)
        cleaned.sort(key=lambda record: record.get("occurred_at") or "", reverse=True)
        return cleaned, None

    # ------------------------------------------------------------------ #
    #  Entrypoints                                                       #
    # ------------------------------------------------------------------ #
    def _run(
        self,
        tenant_id: str,
        client_id: str,
        client_secret: str,
        user_email: str,
        since_date: Optional[str] = None,
        before_date: Optional[str] = None,
        max_results: Optional[int] = 100,
        max_workers: Optional[int] = DEFAULT_MAX_WORKERS,
        file_extensions: Optional[List[str]] = None,
        **kwargs,
    ) -> dict:
        """Get Teams recording files for one user from OneDrive."""
        started_at = time.perf_counter()
        try:
            if not tenant_id or not client_id or not client_secret:
                raise ValueError("tenant_id, client_id, and client_secret are required.")

            user_key = user_email.strip()
            if not user_key:
                raise ValueError("user_email is required.")

            max_results = self._coerce_int(
                max_results,
                default=100,
                field_name="max_results",
                minimum=1,
                maximum=500,
            )
            max_workers = self._coerce_int(
                max_workers,
                default=DEFAULT_MAX_WORKERS,
                field_name="max_workers",
                minimum=1,
                maximum=32,
            )
            exts = self._normalize_extensions(file_extensions)
            since, before = self._resolve_window(since_date, before_date)

            creds = {
                "tenant_id": tenant_id,
                "client_id": client_id,
                "client_secret": client_secret,
            }
            recordings, note = self._list_user_recordings(
                creds=creds,
                user_key=user_key,
                file_extensions=exts,
                since=since,
                before=before,
                max_workers=max_workers,
            )

            limited = recordings[:max_results]
            elapsed_seconds = time.perf_counter() - started_at
            logger.info(
                "Fetched %d recording files for user '%s' in %.3fs",
                len(limited),
                user_key,
                elapsed_seconds,
            )

            message_payload: Dict[str, Any] = {
                "user": user_key,
                "window": {"since": since.isoformat(), "before": before.isoformat()},
                "total_events": len(limited),
                "events": limited,
                "recordings": limited,
            }
            if note:
                message_payload["note"] = note

            result: Dict[str, Any] = {
                "success": True,
                "message": message_payload,
                "user": user_key,
                "window": {"since": since.isoformat(), "before": before.isoformat()},
                "total_events": len(limited),
                "events": limited,
                "recordings": limited,
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                    "execution_time_seconds": round(elapsed_seconds, 3),
                },
            }
            if note:
                result["note"] = note
            return result

        except (ValueError, PermissionError, RuntimeError) as exc:
            logger.error("Error in GetTeamsRecordingsByUserTool: %s", exc)
            return self._build_error_response(str(exc), type(exc).__name__)
        except requests.exceptions.Timeout:
            logger.error("GetTeamsRecordingsByUserTool request to Graph timed out")
            return self._build_error_response(
                "Request to Microsoft Graph timed out. Please retry.",
                "Timeout",
                extra_metainfo={"error": "timeout"},
            )
        except requests.exceptions.ConnectionError:
            logger.error("GetTeamsRecordingsByUserTool failed to connect to Graph")
            return self._build_error_response(
                "Could not reach Microsoft Graph. Check network connectivity.",
                "ConnectionError",
                extra_metainfo={"error": "connection_error"},
            )
        except Exception as exc:
            logger.exception("Unexpected error in GetTeamsRecordingsByUserTool")
            return self._build_error_response(
                f"Unexpected error: {exc}",
                type(exc).__name__,
            )

    async def _arun(
        self,
        tenant_id: str,
        client_id: str,
        client_secret: str,
        user_email: str,
        since_date: Optional[str] = None,
        before_date: Optional[str] = None,
        max_results: Optional[int] = 100,
        max_workers: Optional[int] = DEFAULT_MAX_WORKERS,
        file_extensions: Optional[List[str]] = None,
        **kwargs,
    ) -> dict:
        """Async wrapper around the blocking implementation."""
        import asyncio
        from functools import partial

        loop = asyncio.get_running_loop()
        fn = partial(
            self._run,
            tenant_id,
            client_id,
            client_secret,
            user_email,
            since_date,
            before_date,
            max_results,
            max_workers,
            file_extensions,
            **kwargs,
        )
        return await loop.run_in_executor(None, fn)