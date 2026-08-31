import json
import uuid
import logging
import asyncio
from contextlib import nullcontext

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from langfuse import propagate_attributes
from langfuse_client import langfuse

from administration.permissions import ExecutionLimitPermission
from administration.utils import check_model_access
from platform_chat.context import ACTION_TYPES, PAGE_CONTEXT_SCHEMA, normalize_page_context
from .services.agent import stream_platform_chat, PLATFORM_AGENT_NAME
from utils.sse import sse_streaming_response
from workflow_chat.views import _get_available_models

logger = logging.getLogger(__name__)


class SSERenderer(BaseRenderer):
    """Passthrough renderer so DRF accepts Accept: text/event-stream."""

    media_type = "text/event-stream"
    format = "sse"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


class PlatformChatView(APIView):
    renderer_classes = [SSERenderer, JSONRenderer]
    permission_classes = [IsAuthenticated, ExecutionLimitPermission]

    def get_renderers(self):
        if self.request.method == "GET":
            return [JSONRenderer()]
        return [SSERenderer(), JSONRenderer()]

    def post(self, request):
        message = request.data.get("message", "").strip()
        if not message:
            return Response({"status": "error", "message": "message is required"}, status=400)

        session_id = request.data.get("session_id") or str(uuid.uuid4())
        model = request.data.get("model", "gpt-5.4-mini")
        raw_page_context = request.data.get("page_context") or None
        if not raw_page_context and request.data.get("workflow") is not None:
            raw_page_context = {"page": "other", "workflow": request.data.get("workflow")}
        page_context = normalize_page_context(raw_page_context)
        user = request.user
        # WSGI dev servers cross sync/async boundaries per streamed chunk; this
        # can break OTEL context detach in tracing context managers.
        enable_tracing = "wsgi.version" not in request.META

        if not check_model_access(user, model):
            return Response(
                {
                    "status": "error",
                    "message": f"You do not have access to model '{model}'.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        username = user.username if user.is_authenticated else "Anonymous"

        async def _event_stream_async():
            # Comment frame so nginx/proxies flush the connection before model tokens.
            yield ": stream-open\n\n"

            try:
                observation_ctx = (
                    langfuse.start_as_current_observation(as_type="span", name="PlatformChatView")
                    if enable_tracing
                    else nullcontext()
                )
                attributes_ctx = (
                    propagate_attributes(
                        session_id=session_id,
                        user_id=username,
                        metadata={"endpoint": "platform-chat", "model": model},
                    )
                    if enable_tracing
                    else nullcontext()
                )
                with observation_ctx as span:
                    with attributes_ctx:
                        async for chunk in stream_platform_chat(
                            user=user,
                            message=message,
                            session_id=session_id,
                            model=model,
                            page_context=page_context,
                            enable_tracing=enable_tracing,
                        ):
                            yield f"data: {json.dumps(chunk)}\n\n"
                        if enable_tracing and span is not None:
                            span.update(input=message, output="stream_complete")
                if enable_tracing:
                    langfuse.flush()
            except Exception as exc:
                yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

        if "wsgi.version" not in request.META:
            # ASGI (uvicorn/daphne): pass async generator directly for native streaming.
            return sse_streaming_response(_event_stream_async())

        def _event_stream():
            """Sync wrapper for WSGI dev servers — iterates async stream on one dedicated loop."""
            loop = asyncio.new_event_loop()
            agen = _event_stream_async().__aiter__()
            try:
                try:
                    while True:
                        try:
                            yield loop.run_until_complete(agen.__anext__())
                        except StopAsyncIteration:
                            break
                finally:
                    try:
                        loop.run_until_complete(agen.aclose())
                    except Exception:
                        pass
            finally:
                loop.close()

        return sse_streaming_response(_event_stream())

    def get(self, request):
        return Response({
            "status": "success",
            "message": "Platform Chat API",
            "available_models": _get_available_models(request.user),
            "default_model": "gpt-5.4-mini",
            "page_context_schema": PAGE_CONTEXT_SCHEMA,
            "action_types": ACTION_TYPES,
        })


class PlatformChatHistoryView(APIView):
    """Load message history for a single session by tab_id (UUID)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        session_id = request.query_params.get("session_id")
        if not session_id:
            return Response({"status": "error", "message": "session_id required"}, status=400)

        from agents.models import ChatHistory
        try:
            chat = ChatHistory.objects.get(
                tab_id=session_id,
                user=request.user,
                agent_name=PLATFORM_AGENT_NAME,
                is_deleted=False,
            )
        except ChatHistory.DoesNotExist:
            return Response({"messages": [], "session_id": session_id})

        messages = []
        for m in (chat.chat_history or []):
            role = m.get("from") or m.get("role", "user")
            entry = {
                "role": "user" if role == "user" else "assistant",
                "content": m.get("message", m.get("content", "")),
            }
            action_data = m.get("action_data")
            if action_data:
                entry["action_data"] = action_data
            messages.append(entry)

        return Response({
            "session_id": str(chat.tab_id),
            "tab_id": str(chat.tab_id),
            "db_id": chat.id,
            "tab_name": chat.tab_name,
            "messages": messages,
        })


class PlatformChatSessionsView(APIView):
    """List and delete platform chat sessions for the current user."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """List all platform chat sessions, newest first."""
        from agents.models import ChatHistory
        sessions = (
            ChatHistory.objects
            .filter(user=request.user, agent_name=PLATFORM_AGENT_NAME, is_deleted=False)
            .order_by("-created_at")
            .values("id", "tab_id", "tab_name", "created_at", "chat_len")
        )
        result = [
            {
                "db_id": s["id"],
                "tab_id": str(s["tab_id"]),
                "tab_name": s["tab_name"] or "New conversation",
                "created_at": s["created_at"].isoformat() if s["created_at"] else None,
                "message_count": s["chat_len"],
            }
            for s in sessions
        ]
        return Response({"sessions": result})

    def delete(self, request):
        """Soft-delete a session by db_id or session_id (tab_id)."""
        db_id = request.data.get("db_id")
        session_id = request.data.get("session_id")
        if not db_id and not session_id:
            return Response({"error": "db_id or session_id required"}, status=400)
        from agents.models import ChatHistory
        try:
            if db_id:
                chat = ChatHistory.objects.get(
                    id=db_id, user=request.user, agent_name=PLATFORM_AGENT_NAME
                )
            else:
                chat = ChatHistory.objects.get(
                    tab_id=session_id,
                    user=request.user,
                    agent_name=PLATFORM_AGENT_NAME,
                    is_deleted=False,
                )
            chat.is_deleted = True
            chat.save(update_fields=["is_deleted"])
            return Response({"message": "Session deleted."})
        except ChatHistory.DoesNotExist:
            return Response({"error": "Session not found."}, status=404)
