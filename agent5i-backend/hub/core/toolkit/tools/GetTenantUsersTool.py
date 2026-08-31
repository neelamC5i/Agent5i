"""
Tool for fetching all users in a Microsoft 365 tenant.
Optionally filter by group membership. Requires Users.Read.All permission.
"""

import base64
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional, Type

import requests
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
MAX_RETRIES = 3
DEFAULT_RETRY_AFTER = 5
TOKEN_EXPIRY_BUFFER = 60


class GetTenantUsersInput(BaseModel):
    """Input schema for getting tenant users"""
    tenant_id: str = Field(description="Azure AD tenant ID (Entra ID → Overview → Tenant ID)")
    client_id: str = Field(description="Azure AD application client ID")
    client_secret: str = Field(description="Azure AD application client secret")
    group_email: Optional[str] = Field(default=None, description="Optional: Filter by group email (e.g. 'teamname@company.onmicrosoft.com')")
    group_name: Optional[str] = Field(default=None, description="Optional: Filter by group name (e.g. 'Engineering Team'). Use group_email if available.")


class GetTenantUsersTool(BaseTool):
    """Tool for fetching all users in a Microsoft 365 tenant"""

    name: str = "GetTenantUsersTool"
    description: str = "Get all users in a Microsoft 365 tenant, optionally filtered by group membership"
    args_schema: Type[BaseModel] = GetTenantUsersInput

    _token_cache: Dict[str, Dict[str, Any]] = {}

    def _get_token(self, tenant_id: str, client_id: str, client_secret: str) -> str:
        """Acquire (and cache) an app-only access token via client-credentials flow."""
        from datetime import datetime, timedelta, timezone

        scope = "https://graph.microsoft.com/.default"
        cache_key = f"{tenant_id}:{scope}"

        now_utc = datetime.now(tz=timezone.utc)
        cached = self._token_cache.get(cache_key)
        if cached and now_utc < (cached["expires_at"] - timedelta(seconds=TOKEN_EXPIRY_BUFFER)):
            return cached["access_token"]

        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"

        try:
            resp = requests.post(
                token_url,
                data={
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "scope": scope,
                    "grant_type": "client_credentials",
                },
                timeout=15,
            )
        except requests.exceptions.RequestException as exc:
            raise RuntimeError(f"Network error while acquiring token: {exc}")

        if not resp.ok:
            logger.error("Token acquisition failed: %s", resp.text)
            raise PermissionError(
                f"Failed to acquire an application token. Verify tenant_id, client_id, and client_secret. "
                f"Response: {resp.text}"
            )

        tokens = resp.json()
        access_token = tokens.get("access_token")
        if not access_token:
            raise PermissionError("Azure AD returned no access_token.")

        try:
            expires_in = int(tokens.get("expires_in", 3599))
        except (TypeError, ValueError):
            expires_in = 3599

        from datetime import datetime, timedelta, timezone
        self._token_cache[cache_key] = {
            "access_token": access_token,
            "expires_at": datetime.now(tz=timezone.utc) + timedelta(seconds=expires_in),
        }
        return access_token

    def _raise_for_api_error(self, response: requests.Response) -> None:
        """Raise typed exceptions for API failures."""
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
                f"Authentication failed — the app token may be invalid. [{code}] {msg}"
            )
        if status == 403:
            raise PermissionError(
                f"Permission denied. Required permission: Users.Read.All on Microsoft Graph. [{code}] {msg}"
            )
        if status == 404:
            raise ValueError(f"Resource not found. [{code}] {msg}")
        if status == 429:
            raise RuntimeError(f"Rate limit exceeded. Please wait a moment and retry.")
        raise RuntimeError(f"API error (HTTP {status}): [{code}] {msg}")

    def _graph_get(self, endpoint: str, access_token: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """GET a Graph endpoint with automatic retry on 429/5xx."""
        url = endpoint if endpoint.startswith("http") else f"{GRAPH_BASE}{endpoint}"

        for attempt in range(MAX_RETRIES + 1):
            resp = requests.get(
                url,
                headers={"Authorization": f"Bearer {access_token}"},
                params=params,
                timeout=30,
            )
            if resp.status_code in (429, 503) and attempt < MAX_RETRIES:
                wait = int(resp.headers.get("Retry-After", DEFAULT_RETRY_AFTER))
                logger.warning("Throttled by Graph (HTTP %s); retrying in %ss", resp.status_code, wait)
                time.sleep(wait)
                continue
            self._raise_for_api_error(resp)
            return resp.json()

        self._raise_for_api_error(resp)
        return {}

    def _graph_get_all(self, endpoint: str, access_token: str, params: Optional[Dict[str, Any]] = None, cap: Optional[int] = None) -> List[Dict[str, Any]]:
        """Follow @odata.nextLink and return concatenated `value` array (up to `cap`)."""
        items: List[Dict[str, Any]] = []
        data = self._graph_get(endpoint, access_token, params)
        while True:
            items.extend(data.get("value", []))
            if cap is not None and len(items) >= cap:
                return items[:cap]
            next_link = data.get("@odata.nextLink")
            if not next_link:
                return items
            data = self._graph_get(next_link, access_token)

    def _resolve_group(self, group_email: Optional[str], group_name: Optional[str], access_token: str) -> Dict[str, Any]:
        """Resolve a group by email or name to a group resource."""
        if group_email:
            email = group_email.strip().lower()
            if not email:
                raise ValueError("group_email cannot be empty.")

            result = self._graph_get_all(
                "/groups",
                access_token,
                params={"$filter": f"mail eq '{email}'", "$select": "id,displayName,mail"},
                cap=1,
            )
            if result:
                return result[0]
            raise ValueError(f"No group found with email '{group_email}'.")

        if not group_name:
            return None

        key = group_name.strip()
        if not key:
            raise ValueError("group_name cannot be empty.")

        safe = key.replace("'", "''")
        exact = self._graph_get_all(
            "/groups",
            access_token,
            params={"$filter": f"displayName eq '{safe}'", "$select": "id,displayName,mail"},
            cap=5,
        )
        if exact:
            return exact[0]

        partial = self._graph_get_all(
            "/groups",
            access_token,
            params={"$filter": f"startswith(displayName,'{safe}')", "$select": "id,displayName,mail"},
            cap=5,
        )
        if len(partial) == 1:
            return partial[0]
        if len(partial) > 1:
            names = ", ".join(g.get("displayName", "?") for g in partial)
            raise ValueError(f"'{group_name}' matched multiple groups: {names}. Be more specific.")

        raise ValueError(f"No group found matching '{group_name}'.")

    def _get_all_tenant_users(self, access_token: str, cap: int = 10000) -> List[Dict[str, str]]:
        """Get all users in the tenant."""
        users = self._graph_get_all(
            "/users",
            access_token,
            params={"$select": "id,displayName,userPrincipalName,mail", "$top": 999},
            cap=cap,
        )
        return [
            {"upn": u.get("userPrincipalName"), "name": u.get("displayName"), "mail": u.get("mail"), "id": u.get("id")}
            for u in users
            if u.get("userPrincipalName")
        ]

    def _get_group_member_upns(self, group_id: str, access_token: str, cap: int = 10000) -> List[Dict[str, str]]:
        """Get members of a group."""
        members = self._graph_get_all(
            f"/groups/{group_id}/members",
            access_token,
            params={"$select": "id,displayName,userPrincipalName,mail", "$top": 999},
            cap=cap,
        )
        return [
            {"upn": m.get("userPrincipalName"), "name": m.get("displayName"), "mail": m.get("mail"), "id": m.get("id")}
            for m in members
            if m.get("userPrincipalName")
        ]

    def _run(
        self,
        tenant_id: str,
        client_id: str,
        client_secret: str,
        group_email: Optional[str] = None,
        group_name: Optional[str] = None,
        **kwargs
    ) -> dict:
        """Get all users in the tenant, optionally filtered by group."""
        try:
            if not tenant_id or not client_id or not client_secret:
                raise ValueError("tenant_id, client_id, and client_secret are required.")

            access_token = self._get_token(tenant_id, client_id, client_secret)

            if group_email or group_name:
                group_info = self._resolve_group(group_email, group_name, access_token)
                if group_info:
                    group_id = group_info.get("id")
                    users = self._get_group_member_upns(group_id, access_token)
                    logger.info(f"Successfully fetched {len(users)} members from group '{group_info.get('displayName')}'")
                    result = {
                        "success": True,
                        "message": str(users),
                        "filter_type": "group",
                        "group_name": group_info.get("displayName"),
                        "group_id": group_id,
                        "total_users": len(users),
                        "users": users,
                        "metainfo": {
                            "prompt_tokens": 0,
                            "completion_tokens": 0,
                            "total_tokens": 0,
                            "total_cost": 0,
                        }
                    }
                    return result
            else:
                users = self._get_all_tenant_users(access_token)
                logger.info(f"Successfully fetched {len(users)} users from tenant")
                result = {
                    "success": True,
                    "message": str(users),
                    "filter_type": "all",
                    "tenant_id": tenant_id,
                    "total_users": len(users),
                    "users": users,
                    "metainfo": {
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "total_tokens": 0,
                        "total_cost": 0,
                    }
                }
                return result

        except (ValueError, PermissionError, RuntimeError) as exc:
            error_result = {
                "success": False,
                "message": str(exc),
                "metainfo": {"error": str(exc)}
            }
            logger.error(f"Error in GetTenantUsersTool: {exc}")
            return error_result

        except requests.exceptions.Timeout:
            error_result = {
                "success": False,
                "message": "Request timed out. Please retry.",
                "metainfo": {"error": "timeout"}
            }
            return error_result

        except requests.exceptions.ConnectionError:
            error_result = {
                "success": False,
                "message": "Could not reach the Microsoft Graph API. Check network connectivity.",
                "metainfo": {"error": "connection_error"}
            }
            return error_result

        except Exception as exc:
            logger.exception("Unexpected error in GetTenantUsersTool")
            error_result = {
                "success": False,
                "message": f"Unexpected error: {exc}",
                "metainfo": {"error": str(exc)}
            }
            return error_result

    async def _arun(
        self,
        tenant_id: str,
        client_id: str,
        client_secret: str,
        group_email: Optional[str] = None,
        group_name: Optional[str] = None,
        **kwargs
    ) -> dict:
        """Async version of the tool"""
        return self._run(tenant_id, client_id, client_secret, group_email, group_name, **kwargs)
