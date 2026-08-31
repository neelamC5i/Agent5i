"""
Platform chat agent service — thin orchestrator around PlatformChatAgent.
"""

import asyncio
import logging
from typing import AsyncGenerator, Optional

from asgiref.sync import sync_to_async
from django.db.models import F

from hub.core.agents.PlatformChatAgent import PLATFORM_AGENT_NAME, PlatformChatAgent
from platform_chat.context import extract_workflow, normalize_page_context, normalize_workflow
from platform_chat.services.tools import bind_user, _current_user

logger = logging.getLogger(__name__)

# Re-export for views and other modules
__all__ = ["PLATFORM_AGENT_NAME", "stream_platform_chat"]


async def _load_recipe_workflow(user, recipe_id) -> Optional[dict]:
    from recipes.models import Recipe
    from platform_chat.context import normalize_workflow

    try:
        recipe = await Recipe.objects.aget(
            id=recipe_id, author_id=user.id, is_deleted=False
        )
        return normalize_workflow(recipe.workflow)
    except Recipe.DoesNotExist:
        return None


# Canvas survives across turns of one chat session so multi-turn building
# ("add an agent" → "now save it") works from any page, not just the editor.
_CANVAS_CACHE_TTL = 60 * 60 * 24  # 24h


def _canvas_cache_key(user_id, session_id: str) -> str:
    return f"platform_chat_canvas_{user_id}_{session_id}"


def _load_session_canvas(user_id, session_id: str):
    """Return (workflow, recipe_id) cached for this chat session, or (None, None)."""
    from django.core.cache import cache

    entry = cache.get(_canvas_cache_key(user_id, session_id))
    if isinstance(entry, dict) and "workflow" in entry:
        return normalize_workflow(entry.get("workflow")), entry.get("recipe_id")
    return normalize_workflow(entry), None


def _save_session_canvas(user_id, session_id: str, workflow: Optional[dict], recipe_id=None) -> None:
    from django.core.cache import cache

    if workflow is not None:
        cache.set(
            _canvas_cache_key(user_id, session_id),
            {"workflow": workflow, "recipe_id": recipe_id},
            _CANVAS_CACHE_TTL,
        )


def _has_content(wf: Optional[dict]) -> bool:
    return bool(wf and (wf.get("nodes") or wf.get("stickyNotes")))


async def _get_chat_db_id(user, session_id: str) -> Optional[int]:
    from agents.models import ChatHistory

    try:
        chat = await ChatHistory.objects.aget(
            tab_id=session_id,
            user_id=user.id,
            agent_name=PLATFORM_AGENT_NAME,
            is_deleted=False,
        )
        return chat.id
    except ChatHistory.DoesNotExist:
        return None


async def stream_platform_chat(
    user,
    message: str,
    session_id: str,
    model: str = "gpt-5.4-mini",
    page_context: Optional[dict] = None,
    workflow: Optional[dict] = None,
    enable_tracing: bool = True,
    *,
    await_background_work: bool = False,
) -> AsyncGenerator:
    """
    Stream a platform chat turn via PlatformChatAgent.

    Yields SSE-compatible dicts:
      chunk, tool_start, tool_end, action, done, error
    """
    from workflow_chat.services.catalog_service import get_workflow_catalog
    from workflow_chat.tools.workflow_tools import (
        bind_execution_context,
        bind_workflow_catalog,
        cleanup_workflow_execution,
        get_current_workflow,
        init_workflow_execution,
    )

    from workflow_chat.services.workflow_service import WorkflowService

    normalized_ctx = normalize_page_context(page_context)
    ctx_token = bind_user(user)
    action_events = []

    # Always attach an in-memory canvas so workflow tools work when creating
    # orchestrations from home/list/agent pages (not only the visual editor).
    # Source priority: live editor canvas > saved recipe (orchestration_edit,
    # no unsaved changes) > this session's cached canvas from earlier turns >
    # saved recipe fallback > empty.
    wf = extract_workflow(normalized_ctx) if normalized_ctx else normalize_workflow(workflow)
    page = normalized_ctx.get("page") if normalized_ctx else None
    recipe_id = normalized_ctx.get("recipe_id") if normalized_ctx else None
    unsaved = bool(normalized_ctx.get("unsaved_changes")) if normalized_ctx else False

    canvas_recipe_id = recipe_id if _has_content(wf) else None
    if recipe_id and page == "orchestration_edit" and not unsaved:
        db_wf = await _load_recipe_workflow(user, recipe_id)
        if db_wf is not None:
            wf = db_wf
            canvas_recipe_id = recipe_id
    if not _has_content(wf):
        cached_wf, cached_recipe_id = await sync_to_async(_load_session_canvas)(
            user.id, session_id
        )
        if _has_content(cached_wf):
            wf = cached_wf
            canvas_recipe_id = cached_recipe_id
    if not _has_content(wf) and recipe_id and not (page == "orchestration_edit" and not unsaved):
        db_wf = await _load_recipe_workflow(user, recipe_id)
        if db_wf is not None:
            wf = db_wf
            canvas_recipe_id = recipe_id
    if wf is None:
        wf = WorkflowService.get_empty_workflow()

    init_workflow_execution(session_id, wf)
    bind_execution_context(session_id)
    if canvas_recipe_id is not None:
        from workflow_chat.tools.workflow_tools import set_canvas_meta

        set_canvas_meta("recipe_id", canvas_recipe_id)
    workflow_initialized = True

    try:
        catalog = await sync_to_async(get_workflow_catalog)(user)
        bind_workflow_catalog(catalog)
        agent = await PlatformChatAgent.create(
            {
                "user": user,
                "user_id": user.id,
                "username": user.username,
                "model": model,
                "page_context": normalized_ctx,
                "catalog": catalog,
                "session_id": session_id,
                "workflow": wf,
                "enable_tracing": enable_tracing,
            }
        )

        total_tokens = 0
        async for chunk in agent.execute_stream(message, action_events_out=action_events):
            if chunk.get("type") == "done":
                total_tokens = chunk.get("metainfo", {}).get("total_tokens", 0)
                db_id = await _get_chat_db_id(user, session_id)
                chunk["session_id"] = session_id
                chunk["tab_id"] = session_id
                if db_id is not None:
                    chunk["db_id"] = db_id
                    chunk.setdefault("metainfo", {})["db_id"] = db_id
                from workflow_chat.services.workflow_service import WorkflowService

                chunk["workflow"] = WorkflowService.ensure_sequential_edges(
                    get_current_workflow()
                )
                yield chunk
                if total_tokens > 0:
                    if await_background_work:
                        await _track_token_usage_safe(user, total_tokens)
                    else:
                        asyncio.create_task(_track_token_usage_safe(user, total_tokens))
                continue
            yield chunk

    except ValueError as exc:
        yield {"type": "error", "message": str(exc)}
    except Exception as exc:
        logger.exception("stream_platform_chat error")
        yield {"type": "error", "message": str(exc)}
    finally:
        if workflow_initialized:
            try:
                from workflow_chat.tools.workflow_tools import get_canvas_meta

                await sync_to_async(_save_session_canvas)(
                    user.id,
                    session_id,
                    get_current_workflow(),
                    get_canvas_meta("recipe_id"),
                )
            except Exception:
                logger.warning("Failed to cache session canvas", exc_info=True)
            cleanup_workflow_execution(session_id)
        try:
            _current_user.reset(ctx_token)
        except ValueError:
            # If the stream is cancelled from a different context/thread boundary,
            # contextvar reset can fail during generator teardown.
            logger.debug("platform_chat user context reset skipped due to context mismatch")


async def _track_token_usage_safe(user, total_tokens: int):
    try:
        await _track_token_usage(user, total_tokens)
    except Exception:
        logger.warning("Token tracking failed", exc_info=True)


async def _track_token_usage(user, total_tokens: int):
    if total_tokens <= 0:
        return
    from administration.models import TokenUsage, UserAccess

    await TokenUsage.objects.acreate(
        user=user,
        token_count=total_tokens,
        cost=None,
        source="platform_chat",
        status=True,
    )
    await UserAccess.objects.filter(user=user).aupdate(
        tokens_used=F("tokens_used") + total_tokens,
        executions_used=F("executions_used") + 1,
    )
