"""Bot Framework JWT validation for inbound Teams activities."""

from __future__ import annotations

import logging
import time
from typing import Any

import jwt
import requests
from django.conf import settings

from teams_bot.exceptions import BotFrameworkAuthError

logger = logging.getLogger(__name__)

OPENID_CONFIG_URL = "https://login.botframework.com/v1/.well-known/openidconfiguration"
TOKEN_ISSUER = "https://api.botframework.com"
_JWKS_CACHE: dict[str, Any] = {"keys": None, "fetched_at": 0.0}
_JWKS_TTL_SECONDS = 60 * 60


def _teams_bot_enabled() -> bool:
    return getattr(settings, "TEAMS_BOT_ENABLED", False)


def _skip_auth() -> bool:
    return bool(getattr(settings, "DEBUG", False) and getattr(settings, "TEAMS_BOT_SKIP_AUTH", False))


def _app_id() -> str:
    app_id = getattr(settings, "MICROSOFT_APP_ID", "") or ""
    if not app_id:
        raise BotFrameworkAuthError("MICROSOFT_APP_ID is not configured.")
    return app_id


def _get_openid_config() -> dict:
    resp = requests.get(OPENID_CONFIG_URL, timeout=15)
    resp.raise_for_status()
    return resp.json()


def _get_jwks() -> list[dict]:
    now = time.time()
    if _JWKS_CACHE["keys"] and (now - _JWKS_CACHE["fetched_at"]) < _JWKS_TTL_SECONDS:
        return _JWKS_CACHE["keys"]
    config = _get_openid_config()
    jwks_uri = config.get("jwks_uri")
    if not jwks_uri:
        raise BotFrameworkAuthError("OpenID configuration missing jwks_uri.")
    resp = requests.get(jwks_uri, timeout=15)
    resp.raise_for_status()
    keys = resp.json().get("keys", [])
    _JWKS_CACHE["keys"] = keys
    _JWKS_CACHE["fetched_at"] = now
    return keys


def _find_signing_key(token: str) -> Any:
    header = jwt.get_unverified_header(token)
    kid = header.get("kid")
    for key_data in _get_jwks():
        if key_data.get("kid") == kid:
            return jwt.algorithms.RSAAlgorithm.from_jwk(key_data)
    raise BotFrameworkAuthError("Signing key not found for Bot Framework token.")


def validate_bot_framework_token(auth_header: str | None) -> dict:
    """
    Validate the Authorization Bearer JWT from Bot Framework.

    Returns decoded claims on success.
    """
    if not _teams_bot_enabled():
        raise BotFrameworkAuthError("Teams bot integration is disabled.")

    if _skip_auth():
        logger.warning("TEAMS_BOT_SKIP_AUTH is enabled — skipping Bot Framework JWT validation.")
        return {"serviceUrl": "https://smba.trafficmanager.net/teams/"}

    if not auth_header or not auth_header.startswith("Bearer "):
        raise BotFrameworkAuthError("Missing Bot Framework Authorization header.")

    token = auth_header[7:].strip()
    if not token:
        raise BotFrameworkAuthError("Empty Bot Framework bearer token.")

    signing_key = _find_signing_key(token)
    app_id = _app_id()
    claims = jwt.decode(
        token,
        signing_key,
        algorithms=["RS256"],
        audience=app_id,
        issuer=TOKEN_ISSUER,
        options={"require": ["exp", "aud", "iss"]},
    )
    return claims
