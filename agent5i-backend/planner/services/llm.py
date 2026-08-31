"""
LLM clients for the planner module.

Provides:
  - AzureOpenAIClient: raw OpenAI SDK wrapper (used by synthesizer, suggestions)
  - build_chat_llm / build_structured_llm: LangChain factory (used by LangGraph nodes)
  - Shared retry logic and token tracking
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
import time
from typing import Any, Callable, Dict, List, Optional, Type, TypeVar, Union

from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    retry_if_exception_type,
    stop_after_attempt,
    wait_random_exponential,
)

from hub.config import PLANNER_CONFIG

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Endpoint resolution
# ---------------------------------------------------------------------------
#
# We support TWO endpoint styles and auto-detect which one is configured:
#
#   (A) Classic Azure OpenAI:
#         https://<resource>.openai.azure.com/
#       → use AzureChatOpenAI(azure_endpoint=..., azure_deployment=...,
#                             api_version=..., api_key=...)
#       Request URL becomes:
#         /openai/deployments/<deployment>/chat/completions?api-version=<ver>
#
#   (B) Azure AI Foundry / OpenAI-compatible v1 route:
#         https://<resource>.services.ai.azure.com/openai/v1
#       → use ChatOpenAI(base_url=..., model=<deployment>, api_key=...)
#       Request URL becomes:
#         /openai/v1/chat/completions   (SDK appends /chat/completions)
#
# The two are NOT interchangeable — mixing them (e.g. giving a Foundry
# base_url that already includes /chat/completions or ?api-version=) makes
# the SDK build a malformed URL such as
#   .../models/chat/completions?api-version=.../chat/completions
# _normalize_endpoint() strips that kind of trailing junk so misconfigured
# env vars degrade gracefully.
_RAW_ENDPOINT = PLANNER_CONFIG["azure_openai_endpoint"]
_AZURE_OPENAI_API_KEY = PLANNER_CONFIG["azure_openai_api_key"]
_AZURE_OPENAI_API_VERSION = PLANNER_CONFIG["azure_openai_api_version"]
_AZURE_OPENAI_CHAT_DEPLOYMENT = PLANNER_CONFIG["azure_openai_chat_deployment"]


def _normalize_endpoint(raw: str) -> str:
    """Strip route suffixes / query strings the SDK will append itself."""
    if not raw:
        return raw
    ep = raw.strip()
    # Drop any query string (e.g. ?api-version=... left over from a copy-paste).
    ep = ep.split("?", 1)[0]
    # Drop trailing route fragments the SDK re-appends.
    for suffix in (
        "/chat/completions",
        "/completions",
        "/responses",
        "/models",
    ):
        while ep.endswith(suffix):
            ep = ep[: -len(suffix)]
    return ep.rstrip("/")


_AZURE_OPENAI_ENDPOINT = _normalize_endpoint(_RAW_ENDPOINT)


def _is_foundry_v1_endpoint(endpoint: str) -> bool:
    """Foundry v1 route ends in /openai/v1 (OpenAI-compatible).

    Classic Azure OpenAI (`*.openai.azure.com`) uses the deployment-style URL
    and MUST go through AzureChatOpenAI.
    """
    if not endpoint:
        return False
    ep = endpoint.lower()
    if ep.endswith("/openai/v1"):
        return True
    # Foundry hostnames commonly look like `*.services.ai.azure.com`; treat
    # them as v1 even if the path was omitted (we'll append /openai/v1).
    if ".services.ai.azure.com" in ep and "/openai/deployments/" not in ep:
        return True
    return False


def _foundry_base_url(endpoint: str) -> str:
    """Ensure the base URL ends with /openai/v1 for ChatOpenAI/OpenAI SDK."""
    ep = endpoint.rstrip("/")
    if ep.lower().endswith("/openai/v1"):
        return ep
    return ep + "/openai/v1"


def _classic_azure_endpoint(endpoint: str) -> str:
    """AzureChatOpenAI expects the bare resource URL, no /openai/... suffix."""
    ep = endpoint.rstrip("/")
    for suffix in ("/openai/v1", "/openai"):
        if ep.lower().endswith(suffix):
            ep = ep[: -len(suffix)]
    return ep.rstrip("/")


_USE_FOUNDRY_V1 = _is_foundry_v1_endpoint(_AZURE_OPENAI_ENDPOINT)

# ---------------------------------------------------------------------------
# OpenAI exception detection (shared)
# ---------------------------------------------------------------------------

try:
    from openai import (
        APIConnectionError,
        APITimeoutError,
        InternalServerError,
        RateLimitError,
    )

    _OPENAI_RETRY_TYPES: tuple[type[BaseException], ...] = (
        APIConnectionError,
        APITimeoutError,
        InternalServerError,
        RateLimitError,
    )
except Exception:
    _OPENAI_RETRY_TYPES = tuple()


def _is_retryable_llm_error(exc: BaseException) -> bool:
    if _OPENAI_RETRY_TYPES and isinstance(exc, _OPENAI_RETRY_TYPES):
        return True
    msg = str(exc).lower()
    keywords = (
        "rate_limit", "rate limit", "429", "too many requests",
        "timeout", "timed out",
        "503", "502", "500", "service unavailable",
        "bad gateway", "internal server",
        "connection", "network", "connect",
    )
    return any(k in msg for k in keywords)


_llm_retry = retry(
    reraise=True,
    retry=retry_if_exception(_is_retryable_llm_error),
    stop=stop_after_attempt(3),
    wait=wait_random_exponential(multiplier=1.0, max=8.0),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)


# ---------------------------------------------------------------------------
# Token Tracker
# ---------------------------------------------------------------------------


class TokenTracker:
    MAX_HISTORY = 100

    def __init__(self):
        self.total_prompt_tokens = 0
        self.total_completion_tokens = 0
        self.total_calls = 0
        self.session_start = time.time()

    def record(self, response: Dict[str, Any]) -> None:
        usage = response.get("usage", {})
        self.total_prompt_tokens += usage.get("prompt_tokens", 0)
        self.total_completion_tokens += usage.get("completion_tokens", 0)
        self.total_calls += 1

    def get_stats(self) -> Dict[str, Any]:
        total_tokens = self.total_prompt_tokens + self.total_completion_tokens
        session_duration = time.time() - self.session_start
        return {
            "total_calls": self.total_calls,
            "prompt_tokens": self.total_prompt_tokens,
            "completion_tokens": self.total_completion_tokens,
            "total_tokens": total_tokens,
            "avg_tokens_per_call": total_tokens / max(1, self.total_calls),
            "session_duration_seconds": round(session_duration, 1),
        }


# ---------------------------------------------------------------------------
# Azure OpenAI Client (raw SDK)
# ---------------------------------------------------------------------------


class AzureOpenAIClient:
    """Client for Azure OpenAI with automatic retry and token tracking."""

    def __init__(self):
        self.endpoint = _AZURE_OPENAI_ENDPOINT
        self.api_key = _AZURE_OPENAI_API_KEY
        self.deployment = _AZURE_OPENAI_CHAT_DEPLOYMENT
        self.api_version = _AZURE_OPENAI_API_VERSION
        self.timeout = 60.0
        self.token_tracker = TokenTracker()
        self.client = None

        if not self.endpoint or not self.api_key:
            logger.warning(
                "AZURE_OPENAI_ENDPOINT or AZURE_OPENAI_API_KEY "
                "not configured. LLM calls will fail."
            )
        else:
            try:
                if _USE_FOUNDRY_V1:
                    from openai import OpenAI

                    base_url = _foundry_base_url(self.endpoint)
                    self.client = OpenAI(
                        base_url=base_url,
                        api_key=self.api_key,
                        timeout=self.timeout,
                    )
                    logger.info(
                        "[Planner LLM] OpenAI (Foundry v1) client — base_url=%s model=%s",
                        base_url,
                        self.deployment,
                    )
                else:
                    from openai import AzureOpenAI

                    azure_endpoint = _classic_azure_endpoint(self.endpoint)
                    self.client = AzureOpenAI(
                        azure_endpoint=azure_endpoint,
                        api_key=self.api_key,
                        api_version=self.api_version,
                        timeout=self.timeout,
                    )
                    logger.info(
                        "[Planner LLM] Classic AzureOpenAI client — endpoint=%s deployment=%s api_version=%s",
                        azure_endpoint,
                        self.deployment,
                        self.api_version,
                    )
            except Exception as exc:
                logger.error("[Planner LLM] Failed to initialize: %s", exc)

    @_llm_retry
    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 4000,
        response_format: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Send a chat completion request to Azure OpenAI."""
        if not self.client:
            raise ValueError(
                "Azure OpenAI client not initialized. "
                "Check AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY."
            )

        kwargs: Dict[str, Any] = {
            "model": self.deployment,
            "messages": messages,
            "max_completion_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        client = self.client
        if timeout is not None:
            client = client.with_options(timeout=timeout)

        logger.debug(
            "planner_llm_call_started mode=chat model=%s message_count=%d max_tokens=%d json_mode=%s",
            self.deployment, len(messages), max_tokens, bool(response_format),
        )
        response = client.chat.completions.create(**kwargs)

        usage_dict = {}
        if response.usage:
            usage_dict = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

        result = {
            "content": response.choices[0].message.content,
            "usage": usage_dict,
            "model": response.model or self.deployment,
            "finish_reason": response.choices[0].finish_reason,
        }
        self.token_tracker.record(result)
        logger.info(
            "planner_llm_call_completed mode=chat model=%s finish_reason=%s prompt_tokens=%s completion_tokens=%s",
            result["model"], result["finish_reason"],
            usage_dict.get("prompt_tokens"), usage_dict.get("completion_tokens"),
        )
        return result

    @_llm_retry
    def vision_completion(
        self,
        prompt: str,
        images: List[Union[bytes, str]],
        system_message: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4000,
        response_format: Optional[Dict[str, str]] = None,
        image_mime: str = "image/png",
    ) -> Dict[str, Any]:
        """Send a multimodal (text + image) chat completion."""
        if not self.client:
            raise ValueError(
                "Azure OpenAI client not initialized. "
                "Check AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_API_KEY."
            )

        content_parts: List[Dict[str, Any]] = [{"type": "text", "text": prompt}]
        for img in images:
            if isinstance(img, (bytes, bytearray)):
                b64 = base64.b64encode(bytes(img)).decode("ascii")
                url = f"data:{image_mime};base64,{b64}"
            else:
                url = img
            content_parts.append({
                "type": "image_url",
                "image_url": {"url": url, "detail": "high"},
            })

        messages: List[Dict[str, Any]] = []
        if system_message:
            messages.append({"role": "system", "content": system_message})
        messages.append({"role": "user", "content": content_parts})

        kwargs: Dict[str, Any] = {
            "model": self.deployment,
            "messages": messages,
            "max_completion_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        logger.debug(
            "planner_llm_call_started mode=vision model=%s image_count=%d max_tokens=%d json_mode=%s",
            self.deployment, len(images), max_tokens, bool(response_format),
        )
        response = self.client.chat.completions.create(**kwargs)

        usage_dict = {}
        if response.usage:
            usage_dict = {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens,
            }

        result = {
            "content": response.choices[0].message.content,
            "usage": usage_dict,
            "model": response.model or self.deployment,
            "finish_reason": response.choices[0].finish_reason,
        }
        self.token_tracker.record(result)
        logger.info(
            "planner_llm_call_completed mode=vision model=%s finish_reason=%s prompt_tokens=%s completion_tokens=%s",
            result["model"], result["finish_reason"],
            usage_dict.get("prompt_tokens"), usage_dict.get("completion_tokens"),
        )
        return result

    def extract_json_from_response(self, content: str) -> Optional[Dict[str, Any]]:
        """Extract JSON from LLM response, handling markdown code blocks.

        Delegates to the shared module-level :func:`extract_json_from_llm_response`
        so all LLM JSON extraction goes through one implementation.
        """
        return extract_json_from_llm_response(content)

    def get_usage_stats(self) -> Dict[str, Any]:
        return self.token_tracker.get_stats()


def extract_json_from_llm_response(content: str) -> Optional[Dict[str, Any]]:
    """Extract a JSON object from an LLM response, tolerant of markdown fences.

    Single shared parser for all LLM-node JSON extraction (previously each of
    conversation_analyzer, tracker_node, and AzureOpenAIClient stripped fences
    and parsed slightly differently). Strategy, most-specific first:

      1. Direct ``json.loads`` of the whole string.
      2. Strip lines that are markdown fences (``` / ```json) and retry.
      3. Regex out the first ``{...}`` block (handles one level of nesting and
         prose-wrapped JSON), trying each candidate.

    Returns the parsed dict, or ``None`` if nothing parses. Callers MUST handle
    the ``None`` return.
    """
    if not content:
        return None

    text = content.strip()

    # 1. Direct parse.
    try:
        result = json.loads(text)
        return result if isinstance(result, dict) else None
    except json.JSONDecodeError:
        pass

    # 2. Strip markdown fence lines, then retry.
    if text.startswith("```"):
        stripped = "\n".join(
            line for line in text.split("\n") if not line.strip().startswith("```")
        ).strip()
        try:
            result = json.loads(stripped)
            return result if isinstance(result, dict) else None
        except json.JSONDecodeError:
            pass

    # 3. Fenced ```json {...}``` block.
    fenced = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
    for match in fenced:
        try:
            return json.loads(match)
        except json.JSONDecodeError:
            continue

    # 4. First brace-balanced object embedded in prose.
    for match in re.findall(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", content, re.DOTALL):
        try:
            return json.loads(match)
        except json.JSONDecodeError:
            continue

    return None


# Singleton
_llm_client: Optional[AzureOpenAIClient] = None


def get_llm_client() -> AzureOpenAIClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = AzureOpenAIClient()
    return _llm_client


# ---------------------------------------------------------------------------
# LangChain LLM Factory (for LangGraph nodes)
# ---------------------------------------------------------------------------

DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_MAX_TOKENS = 2048
DEFAULT_TEMPERATURE = 1.0
DEFAULT_RETRY_ATTEMPTS = 3
DEFAULT_RETRY_MAX_WAIT_SECONDS = 30.0


# NOTE on lifecycle (the "Event loop is closed" bug):
#
# Each Django request bridges into async via `asgiref.async_to_sync`, which
# on 3.11+ runs the coroutine under `asyncio.run(...)` in a helper thread —
# a fresh event loop that closes when the coroutine returns.
#
# The trap is inside langchain_openai itself: `_get_default_async_httpx_client`
# in `langchain_openai/chat_models/_client_utils.py` is `@lru_cache`d on
# `(base_url, timeout)`. Every ChatOpenAI built with the same shape shares
# ONE process-wide `httpx.AsyncClient`, whose connection pool ends up bound
# to whichever loop first used it. On the NEXT request (fresh loop), the
# same pool tries to close stale TLS transports whose finalizers do
# `self._loop.call_soon(...)` on a now-closed loop, and everything explodes:
#     RuntimeError: Event loop is closed
# which the OpenAI SDK re-raises as APIConnectionError.
#
# Two things fix this together and both are required:
#
#   1. `build_chat_llm` passes its OWN `http_async_client=httpx.AsyncClient(...)`
#      into ChatOpenAI/AzureChatOpenAI, bypassing the LRU-cached shared
#      client entirely.
#
#   2. Callers invoke every LLM through `ainvoke_llm(...)` (below), which
#      closes that per-instance httpx client synchronously on the currently
#      running loop before returning — so pool lifecycle matches invocation
#      lifecycle, not loop lifecycle.


def build_chat_llm(
    *,
    node_name: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    temperature: float = DEFAULT_TEMPERATURE,
    deployment: str | None = None,
):
    """Build a fresh LangChain chat client for either endpoint style.

    Callers MUST invoke the returned LLM via `ainvoke_llm(...)` (below) so
    the underlying httpx.AsyncClient is torn down before this call
    returns — see the "NOTE on lifecycle" block above for why.

    Auto-selects between:
      - Foundry v1 (OpenAI-compatible)  → langchain_openai.ChatOpenAI
      - Classic Azure OpenAI            → langchain_openai.AzureChatOpenAI

    The endpoint is normalized upstream (see `_normalize_endpoint`) so a
    misconfigured env var containing `/chat/completions` or `?api-version=`
    can't produce a doubled route like
    `.../models/chat/completions?...api-version=.../chat/completions`.
    """
    resolved_deployment = deployment or _AZURE_OPENAI_CHAT_DEPLOYMENT
    if not _AZURE_OPENAI_ENDPOINT:
        raise ValueError(
            "Planner LLM endpoint not configured. Set the endpoint env var "
            "(see hub/config.py PLANNER_CONFIG['azure_openai_endpoint'])."
        )
    if not _AZURE_OPENAI_API_KEY:
        raise ValueError("Planner LLM api key not configured.")
    if not resolved_deployment:
        raise ValueError(
            "Planner LLM deployment name not configured. This must be the "
            "Azure DEPLOYMENT name (not the model name)."
        )

    # IMPORTANT: pass our own `http_async_client` instead of letting
    # langchain_openai fall back to `_get_default_async_httpx_client`.
    # That factory is `@lru_cache`d on (base_url, timeout), so every
    # ChatOpenAI with the same shape shares ONE process-wide
    # httpx.AsyncClient — meaning (a) its connection pool ends up bound to
    # whatever loop first used it (the source of the original "Event loop
    # is closed" crash), and (b) closing it after use kills every other
    # ChatOpenAI instance too ("Cannot send a request, as the client has
    # been closed"). A per-instance client sidesteps both.
    #
    # We use `openai.DefaultAsyncHttpxClient` (NOT a plain
    # `httpx.AsyncClient`) so the client behaves exactly like the LRU-cached
    # default: `follow_redirects=True`, the OpenAI SDK's connection limits,
    # and its `httpx.Timeout` object. Missing those defaults — in particular
    # `follow_redirects=True` — caused Azure Foundry tool-call responses to
    # arrive incomplete, which manifested as a 1-node blueprint fallback.
    from openai import DefaultAsyncHttpxClient

    def _new_http_client() -> Any:
        return DefaultAsyncHttpxClient(timeout=timeout)

    if _USE_FOUNDRY_V1:
        from langchain_openai import ChatOpenAI

        base_url = _foundry_base_url(_AZURE_OPENAI_ENDPOINT)
        logger.debug(
            "build_chat_llm node=%s mode=foundry_v1 base_url=%s model=%s "
            "temperature=%.2f timeout=%ds max_tokens=%d",
            node_name, base_url, resolved_deployment,
            temperature, timeout, max_tokens,
        )
        llm = ChatOpenAI(
            model=resolved_deployment,
            base_url=base_url,
            api_key=_AZURE_OPENAI_API_KEY,
            max_tokens=max_tokens,
            timeout=timeout,
            max_retries=0,
            temperature=temperature,
            http_async_client=_new_http_client(),
        )
    else:
        from langchain_openai import AzureChatOpenAI

        azure_endpoint = _classic_azure_endpoint(_AZURE_OPENAI_ENDPOINT)
        logger.debug(
            "build_chat_llm node=%s mode=classic_azure endpoint=%s deployment=%s "
            "api_version=%s temperature=%.2f timeout=%ds max_tokens=%d",
            node_name, azure_endpoint, resolved_deployment, _AZURE_OPENAI_API_VERSION,
            temperature, timeout, max_tokens,
        )
        llm = AzureChatOpenAI(
            azure_endpoint=azure_endpoint,
            azure_deployment=resolved_deployment,
            api_version=_AZURE_OPENAI_API_VERSION,
            api_key=_AZURE_OPENAI_API_KEY,
            max_tokens=max_tokens,
            timeout=timeout,
            max_retries=0,
            temperature=temperature,
            http_async_client=_new_http_client(),
        )

    return llm


_SchemaT = TypeVar("_SchemaT")


def build_structured_llm(
    schema: Type[_SchemaT],
    *,
    node_name: str,
    method: str = "function_calling",
    max_tokens: int = DEFAULT_MAX_TOKENS,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
    temperature: float = DEFAULT_TEMPERATURE,
    deployment: str | None = None,
):
    """Build a chat LLM wrapped with structured-output enforcement."""
    llm = build_chat_llm(
        node_name=node_name,
        max_tokens=max_tokens,
        timeout=timeout,
        temperature=temperature,
        deployment=deployment,
    )
    return llm.with_structured_output(schema, method=method)


async def _close_llm_async_client(target: Any) -> None:
    """Close the per-instance httpx.AsyncClient (and its wrapping
    openai.AsyncOpenAI) attached to a ChatOpenAI/AzureChatOpenAI.

    Closes the raw httpx.AsyncClient directly — `build_chat_llm` gives each
    LLM its own client (not the LRU-cached shared one), so tearing it down
    here only affects this instance.

    Silent on any error — closing is best-effort cleanup; a failure here
    should never mask the invocation's own outcome.
    """
    if target is None:
        return

    async def _aclose(obj: Any) -> None:
        for name in ("aclose", "close"):
            fn = getattr(obj, name, None)
            if not callable(fn):
                continue
            try:
                result = fn()
                if asyncio.iscoroutine(result):
                    await result
            except Exception:
                logger.debug(
                    "close_llm_async_client: %s.%s suppressed",
                    type(obj).__name__, name, exc_info=True,
                )
            return

    http_client = getattr(target, "http_async_client", None)
    if http_client is not None:
        await _aclose(http_client)

    sdk_client = getattr(target, "root_async_client", None)
    if sdk_client is not None:
        await _aclose(sdk_client)


async def ainvoke_llm(chain: Any, messages: Any, *, base_llm: Any = None) -> Any:
    """Invoke `chain` and tear down its httpx.AsyncClient before returning.

    Every LangChain LLM call in this codebase MUST go through this helper
    rather than calling `.ainvoke()` directly. Rationale is documented at
    the top of this module (see the "NOTE on lifecycle" block): failing
    to close the AsyncOpenAI pool while its loop is still running leaks
    TLS transports whose finalizers later call `loop.call_soon(...)` on
    a closed loop, surfacing as `RuntimeError: Event loop is closed` in
    the *next* request.

    `base_llm` is the raw ChatOpenAI when `chain` is a wrapper such as
    `llm.with_structured_output(...)` — the wrapper doesn't expose
    `root_async_client`, so we need the original for cleanup. Defaults to
    `chain` itself for plain-invocation callers.
    """
    started_at = time.monotonic()
    logger.debug("planner_llm_ainvoke_started chain_type=%s", type(chain).__name__)
    try:
        result = await chain.ainvoke(messages)
        logger.info(
            "planner_llm_ainvoke_completed chain_type=%s duration_ms=%d",
            type(chain).__name__, int((time.monotonic() - started_at) * 1000),
        )
        return result
    finally:
        await _close_llm_async_client(base_llm if base_llm is not None else chain)


_CallableT = TypeVar("_CallableT", bound=Callable[..., Any])


def retryable(
    *,
    attempts: int = DEFAULT_RETRY_ATTEMPTS,
    max_wait: float = DEFAULT_RETRY_MAX_WAIT_SECONDS,
) -> Callable[[_CallableT], _CallableT]:
    """Decorate a callable with retry-with-jitter semantics."""
    _retry_types = _OPENAI_RETRY_TYPES or (Exception,)
    return retry(
        retry=retry_if_exception_type(_retry_types),
        wait=wait_random_exponential(multiplier=1, max=max_wait),
        stop=stop_after_attempt(attempts),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
