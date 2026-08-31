"""
Planner views.

All endpoints use Django REST Framework class-based views with
IsAuthenticated permission (group-based permissions via DRF).
"""

import logging

from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Conversation, ManualProcessVersion, PlannerExport
from .serializers import (
    AgentRecommendationSerializer,
    ChatRequestSerializer,
    ConversationDetailSerializer,
    ConversationSummarySerializer,
    ConversationUpdateSerializer,
    DashboardSerializer,
    DefaultProcessCreateSerializer,
    ExportToOrchestratorConfirmRequestSerializer,
    ExportToOrchestratorPreviewRequestSerializer,
    ManualProcessSummarySerializer,
    ManualProcessVersionSerializer,
    ManualUpdateSerializer,
    ProcessCreateSerializer,
    PromptSuggestionSerializer,
    RevertRequestSerializer,
    SynthesizeResponseSerializer,
    UploadedDocumentSerializer,
    UploadSessionCreateSerializer,
    UploadSessionSerializer,
    WorkflowSchemaSerializer,
)
from .services.chat_graph import SUPPORTED_DOMAINS, resolve_user_domain
from .services.conversation_manager import ConversationManager
from .services.manual_process_service import ManualProcessService
from .services.orchestrator_export.catalog_diff import MatchedNode, diff_against_catalog, resolve_override
from .services.orchestrator_export.mapper import map_blueprint_to_workflow
from .services.orchestrator_export.transfer import create_recipe_from_workflow
from .services.orchestrator_export.validation import validate_blueprint
from .services.reimagination_service import ReimaginationService
from .services.suggestion_service import SuggestionService
from .services.upload_service import UploadService

logger = logging.getLogger(__name__)


# ===========================================================================
# Conversations
# ===========================================================================


class ConversationListView(APIView):
    """GET /planner/conversations/ — list user's conversations."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        limit = int(request.query_params.get("limit", 50))
        offset = int(request.query_params.get("offset", 0))
        limit = min(limit, 100)

        conversations = ConversationManager.list_conversations(
            user=request.user, limit=limit, offset=offset
        )
        serializer = ConversationSummarySerializer(conversations, many=True)
        return Response(serializer.data)


class ConversationDetailView(APIView):
    """
    GET    /planner/conversations/<id>/ — full conversation detail
    PATCH  /planner/conversations/<id>/ — partial update (title / blueprint)
    DELETE /planner/conversations/<id>/ — archive conversation
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        conv = ConversationManager.get_conversation(conversation_id, request.user)
        if not conv:
            return Response(
                {"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND
            )
        serializer = ConversationDetailSerializer(conv)
        return Response(serializer.data)

    def patch(self, request, conversation_id):
        conv = ConversationManager.get_conversation(conversation_id, request.user)
        if not conv:
            return Response(
                {"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND
            )

        serializer = ConversationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if "title" in data and data["title"] is not None:
            conv = ConversationManager.rename_conversation(conv, data["title"])

        if "current_blueprint" in data and data["current_blueprint"] is not None:
            conv = ConversationManager.update_blueprint(conv, data["current_blueprint"])

        return Response(ConversationSummarySerializer(conv).data)

    def delete(self, request, conversation_id):
        conv = ConversationManager.get_conversation(conversation_id, request.user)
        if not conv:
            return Response(
                {"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND
            )
        ConversationManager.archive_conversation(conv)
        return Response({"message": "Conversation archived"})


# ===========================================================================
# Chat
# ===========================================================================


class ChatView(APIView):
    """POST /planner/chat/ — main chat endpoint."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChatRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        message = data["message"]
        # Domain is authoritative from the user's group; the client-sent value is ignored.
        domain = resolve_user_domain(request.user)
        conversation_id = data.get("conversation_id")
        force_generate = data.get("force_generate", False)
        force_reimagine = data.get("force_reimagine", False)
        current_blueprint = data.get("current_blueprint")

        logger.info(
            "planner_chat_requested user_id=%s conversation_id=%s domain=%s force_generate=%s force_reimagine=%s message_length=%d",
            request.user.id, conversation_id, domain, force_generate,
            force_reimagine, len(message),
        )

        # Validate domain
        if domain not in SUPPORTED_DOMAINS:
            logger.warning(
                "planner_chat_rejected user_id=%s conversation_id=%s reason=invalid_domain domain=%s",
                request.user.id, conversation_id, domain,
            )
            return Response(
                {"detail": f"Invalid domain: {domain}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Resolve or create conversation
        conversation = None
        if conversation_id:
            conversation = ConversationManager.get_conversation(
                conversation_id, request.user
            )
            if conversation:
                conversation = ConversationManager.add_message(
                    conversation, "user", message
                )
            else:
                logger.warning(
                    "planner_chat_conversation_not_found user_id=%s requested_conversation_id=%s action=create_new",
                    request.user.id, conversation_id,
                )

        if not conversation:
            conversation = ConversationManager.create_conversation(
                user=request.user, domain=domain, initial_message=message
            )

        # Load conversation state
        conversation_state = conversation.conversation_state or {}

        # Load server blueprint
        server_bp = conversation.current_blueprint
        if not server_bp and conversation_state.get("current_blueprint"):
            server_bp = conversation_state["current_blueprint"]
        if not server_bp and current_blueprint:
            server_bp = current_blueprint

        # Force-reimagine escape hatch: set a durable override so the Enhance
        # button unlocks regardless of bucket percentages, and clear the
        # upload-discovery gate so this turn flows through normal refinement chat.
        # The override is persisted in conversation_state (via update_state), so
        # the gate stays unlocked on later turns. compute_reimagine_gating honors
        # reimagine_forced, so the next response carries can_reimagine=True.
        if force_reimagine:
            conversation_state["reimagine_forced"] = True
            if conversation_state.get("upload_discovery_active"):
                conversation_state["upload_discovery_active"] = False
            logger.info("[chat] force_reimagine: reimagine unlocked for conv=%s", conversation.id)

        # Inject current blueprint into state for delta regeneration
        if server_bp:
            conversation_state["current_blueprint"] = server_bp

        # Build conversation history from DB messages
        conversation_history = [
            {"role": msg.get("role", "user"), "content": msg.get("content", "")}
            for msg in (conversation.messages or [])
        ]

        # Invoke the LangGraph chat pipeline
        from planner.services.chat_graph import run_chat_pipeline

        result = run_chat_pipeline(
            message=message,
            domain=domain,
            user_id=str(request.user.id),
            conversation_history=conversation_history,
            conversation_state=conversation_state,
            force_generate=force_generate,
        )
        logger.info(
            "planner_chat_pipeline_returned user_id=%s conversation_id=%s has_blueprint=%s has_error=%s",
            request.user.id, conversation.id, bool(result.get("blueprint")),
            bool(result.get("error")),
        )

        # Add conversation_id to result
        result["conversation_id"] = str(conversation.id)

        # Persist assistant response
        assistant_msg = result["messages"][-1]["content"] if result["messages"] else ""
        if assistant_msg:
            ConversationManager.add_message(conversation, "assistant", assistant_msg)

        # Persist the generated As-Is blueprint to its dedicated column. The
        # pipeline already mirrors the map into conversation_state, but Project
        # Logs reads the current_blueprint COLUMN (has_blueprint /
        # ConversationDetailSerializer) — without this write the map is invisible
        # on reload and the user is forced back into chat. Mirrors the OLD
        # backend's api/chat.py "Save blueprint if generated" block. Done BEFORE
        # update_state so the latter (which replaces the whole state blob) keeps
        # the blueprint_generated/ready_to_generate flags update_blueprint set.
        blueprint = result.get("blueprint")

        # Normalize node labels BEFORE persistence so the stored map (column and
        # state blob) carries the same labels the response does. Previously this
        # ran only when assembling the HTTP response, so a reload served the
        # label-less map the pipeline emitted. `blueprint` is the same object
        # referenced later as `result_bp`, so this in-place fix covers both.
        if blueprint and blueprint.get("nodes"):
            for node in blueprint["nodes"]:
                if not node.get("label"):
                    node["label"] = (
                        node.get("name") or node.get("id") or "Unknown"
                    )

        blueprint_saved = bool(blueprint and blueprint.get("nodes"))
        if blueprint_saved:
            try:
                # Persist the blueprint column and the state blob together so a
                # failure between the two cannot leave the column and blob
                # desynced (the condition migration 0002 exists to repair).
                with transaction.atomic():
                    ConversationManager.update_blueprint(conversation, blueprint)
                    # Keep the state blob we're about to persist consistent with
                    # the column so the two never desync.
                    cs = result.get("conversation_state")
                    if isinstance(cs, dict):
                        cs["current_blueprint"] = blueprint
                        cs["blueprint_generated"] = True
                    if result.get("conversation_state"):
                        ConversationManager.update_state(
                            conversation, result["conversation_state"]
                        )
            except Exception:
                logger.exception(
                    "Error saving blueprint for conv=%s", conversation.id
                )
        elif result.get("conversation_state"):
            # No blueprint to persist — only the state blob needs updating, so
            # there is no column/blob atomicity concern here.
            ConversationManager.update_state(conversation, result["conversation_state"])

        # Regression guard: a generated map must land in its column, not just
        # the state blob. If this fires, Project Logs will not surface the map.
        if blueprint_saved:
            conversation.refresh_from_db(fields=["current_blueprint"])
            if conversation.current_blueprint is None:
                logger.error(
                    "Blueprint generated but current_blueprint column is NULL "
                    "after save for conv=%s — Project Logs will not surface it",
                    conversation.id,
                )

        # Normalize the raw pipeline output into the response contract the
        # frontend expects. The OLD FastAPI backend returned a ChatResponse
        # (api/chat.py::_build_response): besides the raw fields it adds
        # `ui_state`, `agent_logs`, `can_undo`, and guarantees every blueprint
        # node has a `label`. The migration dropped this envelope and returned
        # the raw LangGraph `final_output`, so the editor — which keys off
        # `ui_state.blueprint_exists` and per-node `label` — saw "No process
        # data provided" even though `blueprint` was present. Re-add the
        # envelope here to restore parity.
        # Node labels were normalized in place before persistence (see above),
        # so `result_bp` already carries them — no second pass needed here.
        result_bp = result.get("blueprint")

        has_blueprint = bool(result_bp) or bool(server_bp)
        result["ui_state"] = {
            "show_generate_button": not has_blueprint,
            "show_edit_controls": has_blueprint,
            "blueprint_exists": has_blueprint,
        }
        result.setdefault("agent_logs", result.get("agent_logs", []) or [])
        result_cs = result.get("conversation_state") or conversation_state or {}
        result["can_undo"] = (
            isinstance(result_cs, dict)
            and len(result_cs.get("blueprint_snapshots", [])) > 1
        )

        logger.info(
            "planner_chat_completed user_id=%s conversation_id=%s blueprint_saved=%s can_undo=%s",
            request.user.id, conversation.id, blueprint_saved, result["can_undo"],
        )

        return Response(result)


# ===========================================================================
# Manual Edit (Process Versions)
# ===========================================================================


class ManualProcessListView(APIView):
    """
    GET  /planner/manual-edit/processes/ — list user's processes
    POST /planner/manual-edit/processes/ — create WORKING process
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        processes = ManualProcessService.list_for_user(request.user)
        serializer = ManualProcessSummarySerializer(processes, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = ProcessCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Resolve domain
        domain = self._resolve_domain(data, request.user)

        process = ManualProcessService.create_working(
            user=request.user,
            name=data["name"],
            nodes=data["nodes"],
            edges=data["edges"],
            domain=domain,
            description=data.get("description", ""),
            chart_id=data.get("chart_id", ""),
            derived_from_id=data.get("derived_from", ""),
            edit_metadata=data.get("edit_metadata"),
            conversation_id=data.get("conversation_id"),
        )

        return Response(
            {
                "success": True,
                "message": "WORKING process created successfully",
                "process_id": process.id,
                "chart_id": process.chart_id,
                "process_type": "WORKING",
                "derived_from": process.derived_from_id,
            },
            status=status.HTTP_201_CREATED,
        )

    def _resolve_domain(self, data, user) -> str:
        """Resolve domain authoritatively from the user's group."""
        return resolve_user_domain(user)


class ManualProcessDefaultCreateView(APIView):
    """
    GET  /planner/manual-edit/processes/default/?chart_id=<id> — load DEFAULT by chart_id
    POST /planner/manual-edit/processes/default/               — create DEFAULT process
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        chart_id = request.query_params.get("chart_id")
        if not chart_id:
            return Response(
                {"detail": "chart_id query parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        default_process = ManualProcessService.get_default_by_chart_id(
            chart_id, user=request.user
        )
        if not default_process:
            return Response(
                {"detail": f"No DEFAULT process found for chart_id: {chart_id}"},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = ManualProcessVersionSerializer(default_process)
        return Response(serializer.data)

    def post(self, request):
        serializer = DefaultProcessCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Domain is authoritative from the user's group.
        domain = resolve_user_domain(request.user)
        conversation_id = data.get("conversation_id")

        process = ManualProcessService.create_default(
            user=request.user,
            name=data["name"],
            nodes=data["nodes"],
            edges=data["edges"],
            domain=domain,
            description=data.get("description", ""),
            generated_by=data.get("generated_by", "LLM"),
            conversation_id=conversation_id,
        )

        return Response(
            {
                "success": True,
                "message": "DEFAULT process created successfully",
                "chart_id": process.chart_id,
                "process_id": process.id,
                "process_type": "DEFAULT",
                "immutable": True,
            },
            status=status.HTTP_201_CREATED,
        )


class ManualProcessDetailView(APIView):
    """
    GET    /planner/manual-edit/processes/<id>/ — get process detail
    PUT    /planner/manual-edit/processes/<id>/ — update (creates new version)
    DELETE /planner/manual-edit/processes/<id>/ — delete WORKING version
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, process_id):
        process = ManualProcessService.get_by_id(process_id, user=request.user)
        if not process:
            return Response(
                {"detail": "Process not found"}, status=status.HTTP_404_NOT_FOUND
            )
        serializer = ManualProcessVersionSerializer(process)
        return Response(serializer.data)

    def put(self, request, process_id):
        serializer = ManualUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        process = ManualProcessService.manual_update(
            user=request.user,
            process_id=process_id,
            nodes=data["nodes"],
            edges=data["edges"],
            edit_metadata=data.get("edit_metadata"),
        )

        return Response(
            {
                "success": True,
                "message": "Process updated successfully",
                "process_id": process.id,
                "chart_id": process.chart_id,
                "process_type": process.process_type,
                "previous_version": process.previous_version_id,
                "derived_from": process.derived_from_id,
            }
        )

    def delete(self, request, process_id):
        ManualProcessService.delete_process(process_id, user=request.user)
        return Response({"message": "Process deleted"})


class ManualProcessRevertView(APIView):
    """POST /planner/manual-edit/processes/revert/ — revert chart to DEFAULT."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = RevertRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Returns a NEW editable WORKING version seeded from the AI DEFAULT;
        # the DEFAULT baseline is preserved so the user can revert again later.
        process = ManualProcessService.revert_to_default(
            user=request.user,
            chart_id=data["chart_id"],
            revert_reason=data["revert_reason"],
        )

        return Response({
            "success": True,
            "message": "Successfully reverted to DEFAULT",
            "process_id": process.id,
            "chart_id": process.chart_id,
            "process_type": "WORKING",
            "derived_from": process.derived_from_id,
            "revert_reason": data["revert_reason"],
            "nodes": process.nodes,
            "edges": process.edges,
            "name": process.name,
        })


class ManualProcessDefaultDetailView(APIView):
    """GET /planner/manual-edit/processes/default/<chart_id>/ — load DEFAULT by chart_id."""

    permission_classes = [IsAuthenticated]

    def get(self, request, chart_id):
        default_process = ManualProcessService.get_default_by_chart_id(
            chart_id, user=request.user
        )
        if not default_process:
            return Response(
                {"detail": f"No DEFAULT process found for chart_id: {chart_id}"},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = ManualProcessVersionSerializer(default_process)
        return Response(serializer.data)


class ManualProcessManualUpdateView(APIView):
    """POST /planner/manual-edit/processes/<id>/manual-update/ — save edits (new WORKING version)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, process_id):
        serializer = ManualUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        process = ManualProcessService.manual_update(
            user=request.user,
            process_id=process_id,
            nodes=data["nodes"],
            edges=data["edges"],
            edit_metadata=data.get("edit_metadata"),
        )

        return Response(
            {
                "success": True,
                "message": "Process updated successfully",
                "process_id": process.id,
                "chart_id": process.chart_id,
                "process_type": process.process_type,
                "previous_version": process.previous_version_id,
                "derived_from": process.derived_from_id,
            }
        )


class ManualProcessEditStatusView(APIView):
    """GET /planner/manual-edit/processes/<id>/edit-status/ — edit status of a process."""

    permission_classes = [IsAuthenticated]

    def get(self, request, process_id):
        process = ManualProcessService.get_by_id(process_id, user=request.user)
        if not process:
            return Response(
                {"detail": "Process not found"}, status=status.HTTP_404_NOT_FOUND
            )

        last_modified_at = process.updated_at or process.created_at
        return Response(
            {
                "process_id": process.id,
                "file_path": "DATABASE",
                "last_modified_at": (
                    last_modified_at.isoformat() if last_modified_at else None
                ),
                "last_modified_by": process.edited_by_name or process.created_by_name,
                # Immutability rules removed: editing any process forks a new
                # WORKING version (the DEFAULT baseline is preserved separately),
                # so every process is always editable.
                "can_edit": True,
                "previous_version": process.previous_version_id,
                "chart_id": process.chart_id,
                "process_type": process.process_type,
                "derived_from": process.derived_from_id,
                "immutable": False,
            }
        )


# ===========================================================================
# Dashboards
# ===========================================================================


class DashboardListView(APIView):
    """GET /planner/dashboards/ — list user's dashboards."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        from .models import Dashboard

        qs = Dashboard.objects.filter(user=request.user)

        # Optional filters
        brand = request.query_params.get("brand")
        country = request.query_params.get("country")
        department = request.query_params.get("department")

        if brand:
            qs = qs.filter(brand=brand)
        if country:
            qs = qs.filter(country=country)
        if department:
            qs = qs.filter(department=department)

        serializer = DashboardSerializer(qs, many=True)
        return Response({"data": serializer.data})


# ===========================================================================
# Suggestions
# ===========================================================================


class SuggestionsView(APIView):
    """GET /planner/suggestions/ — get prompt suggestions."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Domain is authoritative from the user's group; the query param is ignored.
        domain = resolve_user_domain(request.user)

        suggestions = SuggestionService.get_suggestions(request.user, domain)
        return Response({"suggestions": suggestions})


# ===========================================================================
# Upload
# ===========================================================================


class UploadSessionListView(APIView):
    """POST /planner/upload/sessions/ — create upload session."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = UploadSessionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        domain = serializer.validated_data.get("domain", "")

        session = UploadService.create_session(request.user, domain)
        return Response(
            UploadSessionSerializer(session).data,
            status=status.HTTP_201_CREATED,
        )


class UploadSessionDetailView(APIView):
    """GET /planner/upload/sessions/<id>/ — poll session status."""

    permission_classes = [IsAuthenticated]

    def get(self, request, session_id):
        session = UploadService.get_session(session_id, request.user)
        serializer = UploadSessionSerializer(session)
        return Response(serializer.data)


class UploadSessionFilesView(APIView):
    """POST /planner/upload/sessions/<id>/files/ — upload files."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]

    def post(self, request, session_id):
        session = UploadService.get_session(session_id, request.user)
        files = request.FILES.getlist("files")
        if not files:
            return Response(
                {"detail": "No files provided"}, status=status.HTTP_400_BAD_REQUEST
            )

        domain = request.data.get("domain", "")
        idempotency_key = request.headers.get("Idempotency-Key", "")

        documents = UploadService.upload_files(
            session=session,
            user=request.user,
            files=files,
            domain=domain,
            idempotency_key=idempotency_key,
        )

        serializer = UploadedDocumentSerializer(documents, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class UploadSessionFileDeleteView(APIView):
    """DELETE /planner/upload/sessions/<id>/files/<doc_id>/ — remove doc."""

    permission_classes = [IsAuthenticated]

    def delete(self, request, session_id, doc_id):
        session = UploadService.get_session(session_id, request.user)
        UploadService.delete_document(session, doc_id, request.user)
        return Response({"message": "Document deleted"})


class UploadSessionSynthesizeView(APIView):
    """POST /planner/upload/sessions/<id>/synthesize/ — trigger synthesis."""

    permission_classes = [IsAuthenticated]

    def post(self, request, session_id):
        session = UploadService.get_session(session_id, request.user)
        result = UploadService.synthesize_session(session, request.user)
        serializer = SynthesizeResponseSerializer(data=result)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data)


# ===========================================================================
# Agent Recommendation (Reimagination)
# ===========================================================================


class AgentRecommendationView(APIView):
    """POST /planner/agent-recommendation/ — enhance/reimagine a process."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AgentRecommendationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Domain is authoritative from the user's group; the client-sent value is ignored.
        domain = resolve_user_domain(request.user)

        result = ReimaginationService.enhance_process(
            user=request.user,
            process_id=data["id"],
            name=data["name"],
            version=data["version"],
            nodes=data["nodes"],
            edges=data["edges"],
            domain=domain,
            conversation_id=str(data["conversation_id"]) if data.get("conversation_id") else None,
        )

        # Validate/serialize nodes/edges/rationale before returning, mirroring
        # OLD AgentRecommendationResponse. Preserve the {"structured_output": ...}
        # envelope the frontend expects; fall back to the raw result if the
        # pipeline produced a shape the schema can't validate (never 500 here).
        out_serializer = WorkflowSchemaSerializer(data=result)
        if out_serializer.is_valid():
            structured_output: object = out_serializer.validated_data
        else:
            logger.warning(
                "AgentRecommendation result failed response schema validation: %s",
                out_serializer.errors,
            )
            structured_output = result

        # The schema serializer drops keys it doesn't declare, so re-attach the
        # persistence-failure signal (set by enhance_process when the enhanced
        # map could not be saved to a conversation) — the frontend warns on it.
        if isinstance(result, dict) and result.get("_persistence_failed"):
            if isinstance(structured_output, dict):
                structured_output["_persistence_failed"] = True

        logger.info(
            "agent_recommendation_completed user_id=%s process_id=%s conversation_id=%s persistence_failed=%s schema_valid=%s",
            request.user.id, data["id"], data.get("conversation_id"),
            bool(isinstance(result, dict) and result.get("_persistence_failed")),
            not bool(out_serializer.errors),
        )

        return Response({"structured_output": structured_output})


# ===========================================================================
# Export to Orchestrator
# ===========================================================================


def _resolve_catalog_overrides(raw_overrides, user):
    """Validate each user-chosen (kind, name) override against the live SDK
    catalog, dropping any that no longer resolve (e.g. a tool that was
    deleted between preview and confirm) rather than trusting them verbatim."""
    resolved = {}
    dropped = 0
    for node_id, override in (raw_overrides or {}).items():
        kind = override.get("kind")
        name = override.get("name")
        if not kind or not name:
            dropped += 1
            continue
        result = resolve_override(user, kind, name)
        if result is not None:
            resolved[node_id] = {"kind": result["kind"], "name": name, "catalog_entry": result["raw"]}
        else:
            dropped += 1
    if raw_overrides:
        logger.info(
            "orchestrator_overrides_resolved user_id=%s requested_count=%d resolved_count=%d dropped_count=%d",
            user.id, len(raw_overrides), len(resolved), dropped,
        )
    return resolved


class ExportToOrchestratorPreviewView(APIView):
    """POST /planner/conversations/<id>/export-to-orchestrator/preview/ —
    validate + map a Reimagined blueprint without creating anything."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        logger.info(
            "orchestrator_export_preview_started user_id=%s conversation_id=%s",
            request.user.id, conversation_id,
        )
        conv = ConversationManager.get_conversation(conversation_id, request.user)
        if not conv:
            return Response({"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND)
        if not conv.reimagined_blueprint:
            return Response(
                {"detail": "This conversation has no Reimagined process to export yet."},
                status=status.HTTP_409_CONFLICT,
            )

        req_serializer = ExportToOrchestratorPreviewRequestSerializer(data=request.data)
        req_serializer.is_valid(raise_exception=True)
        resolved_overrides = _resolve_catalog_overrides(
            req_serializer.validated_data.get("catalog_overrides"), request.user
        )

        blueprint = conv.reimagined_blueprint
        validation_report = validate_blueprint(blueprint)
        catalog_diff = diff_against_catalog(blueprint, request.user)

        # Reflect resolved overrides in the diff so the preview response shows
        # user-linked nodes as matched rather than still unmatched.
        for node_id, override_data in resolved_overrides.items():
            catalog_diff.unmatched = [u for u in catalog_diff.unmatched if u.node_id != node_id]
            if not catalog_diff.matched_entry_for(node_id):
                catalog_diff.matched.append(MatchedNode(
                    node_id=node_id,
                    matched_name=override_data["name"],
                    matched_kind=override_data["kind"],
                    catalog_entry=override_data["catalog_entry"],
                ))

        mapping = map_blueprint_to_workflow(blueprint, catalog_diff, resolved_overrides, validation_report.back_edges)

        can_confirm = validation_report.is_valid
        logger.info(
            "orchestrator_export_preview_completed user_id=%s conversation_id=%s can_confirm=%s validation_error_count=%d matched_count=%d unmatched_count=%d workflow_node_count=%d",
            request.user.id, conversation_id, can_confirm,
            len(validation_report.errors), len(catalog_diff.matched),
            len(catalog_diff.unmatched), len(mapping.workflow.get("nodes") or []),
        )
        return Response({
            "conversation_id": str(conversation_id),
            "validation": validation_report.to_dict(),
            "catalog_diff": catalog_diff.to_dict(),
            "decision_nodes_mapped": mapping.decision_nodes_mapped,
            "loop_nodes_mapped": mapping.loop_nodes_mapped,
            "preview_workflow": mapping.workflow,
            "can_confirm": can_confirm,
            "blocking_reasons": [] if can_confirm else ["VALIDATION_FAILED"],
        })


class ExportToOrchestratorConfirmView(APIView):
    """POST /planner/conversations/<id>/export-to-orchestrator/confirm/ —
    re-validate + re-map from scratch (never trusts a stale preview payload)
    and create the Orchestrator Recipe."""

    permission_classes = [IsAuthenticated]

    def post(self, request, conversation_id):
        logger.info(
            "orchestrator_export_confirm_started user_id=%s conversation_id=%s",
            request.user.id, conversation_id,
        )
        conv = ConversationManager.get_conversation(conversation_id, request.user)
        if not conv:
            return Response({"detail": "Conversation not found"}, status=status.HTTP_404_NOT_FOUND)
        if not conv.reimagined_blueprint:
            return Response(
                {"detail": "This conversation has no Reimagined process to export yet."},
                status=status.HTTP_409_CONFLICT,
            )

        req_serializer = ExportToOrchestratorConfirmRequestSerializer(data=request.data)
        req_serializer.is_valid(raise_exception=True)
        data = req_serializer.validated_data

        blueprint = conv.reimagined_blueprint
        validation_report = validate_blueprint(blueprint)
        if not validation_report.is_valid:
            logger.warning(
                "orchestrator_export_confirm_rejected user_id=%s conversation_id=%s reason=validation_failed error_codes=%s",
                request.user.id, conversation_id,
                sorted({issue.code for issue in validation_report.errors}),
            )
            return Response(
                {"errors": [i.to_dict() for i in validation_report.errors]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        resolved_overrides = _resolve_catalog_overrides(data.get("catalog_overrides"), request.user)
        catalog_diff = diff_against_catalog(blueprint, request.user)
        mapping = map_blueprint_to_workflow(blueprint, catalog_diff, resolved_overrides, validation_report.back_edges)

        try:
            with transaction.atomic():
                recipe = create_recipe_from_workflow(
                    user=request.user,
                    name=data["name"],
                    description=data.get("description", ""),
                    workflow=mapping.workflow,
                    folder_name=data.get("folder"),
                )
                PlannerExport.objects.create(
                    conversation=conv,
                    user=request.user,
                    recipe_id=recipe.id,
                    recipe_name=recipe.name,
                    blueprint_snapshot=blueprint,
                    mapped_workflow_snapshot=mapping.workflow,
                    warnings=mapping.warnings,
                    decision_nodes_mapped=mapping.decision_nodes_mapped,
                    loop_nodes_mapped=mapping.loop_nodes_mapped,
                )
        except IntegrityError:
            logger.warning(
                "orchestrator_export_confirm_conflict user_id=%s conversation_id=%s reason=duplicate_recipe_name",
                request.user.id, conversation_id,
            )
            return Response(
                {"error": f"A recipe named '{data['name']}' already exists. Please choose a different name."},
                status=status.HTTP_409_CONFLICT,
            )

        logger.info(
            "orchestrator_export_confirm_completed user_id=%s conversation_id=%s recipe_id=%s warning_count=%d decision_mapping_count=%d loop_mapping_count=%d",
            request.user.id, conversation_id, recipe.id, len(mapping.warnings),
            len(mapping.decision_nodes_mapped), len(mapping.loop_nodes_mapped),
        )
        return Response({
            "recipe_id": recipe.id,
            "recipe_name": recipe.name,
            "conversation_id": str(conversation_id),
            "warnings": mapping.warnings,
            "decision_nodes_mapped": mapping.decision_nodes_mapped,
            "loop_nodes_mapped": mapping.loop_nodes_mapped,
            "created_at": recipe.created_on.isoformat() if recipe.created_on else None,
        }, status=status.HTTP_201_CREATED)
