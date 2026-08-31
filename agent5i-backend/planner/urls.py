"""
Planner URL configuration.

All endpoints are prefixed with /api/planner/ (configured in config/urls.py).
"""

from django.urls import path

from .views import (
    AgentRecommendationView,
    ChatView,
    ConversationDetailView,
    ConversationListView,
    DashboardListView,
    ExportToOrchestratorConfirmView,
    ExportToOrchestratorPreviewView,
    ManualProcessDefaultCreateView,
    ManualProcessDefaultDetailView,
    ManualProcessDetailView,
    ManualProcessEditStatusView,
    ManualProcessListView,
    ManualProcessManualUpdateView,
    ManualProcessRevertView,
    SuggestionsView,
    UploadSessionDetailView,
    UploadSessionFileDeleteView,
    UploadSessionFilesView,
    UploadSessionListView,
    UploadSessionSynthesizeView,
)

urlpatterns = [
    # Chat
    path("chat/", ChatView.as_view(), name="planner-chat"),

    # Conversations
    path("conversations/", ConversationListView.as_view(), name="planner-conversations"),
    path("conversations/<uuid:conversation_id>/", ConversationDetailView.as_view(), name="planner-conversation-detail"),

    # Manual Edit (Process Versions)
    # No-slash aliases on the POST/write routes: a POST to the bare (no trailing
    # slash) path triggers Django's APPEND_SLASH 301, which browsers follow as a
    # GET (dropping the body) -> wrong handler / 400. Same workaround already used
    # for user-files/user-workspace in config/urls.py. The frontend calls these
    # without a trailing slash.
    path("manual-edit/processes", ManualProcessListView.as_view()),
    path("manual-edit/processes/", ManualProcessListView.as_view(), name="planner-process-list"),
    path("manual-edit/processes/default", ManualProcessDefaultCreateView.as_view()),
    path("manual-edit/processes/default/", ManualProcessDefaultCreateView.as_view(), name="planner-process-default-create"),
    path("manual-edit/processes/default/<str:chart_id>", ManualProcessDefaultDetailView.as_view()),
    path("manual-edit/processes/default/<str:chart_id>/", ManualProcessDefaultDetailView.as_view(), name="planner-process-default-detail"),
    path("manual-edit/processes/revert", ManualProcessRevertView.as_view()),
    path("manual-edit/processes/revert/", ManualProcessRevertView.as_view(), name="planner-process-revert"),
    path("manual-edit/processes/<str:process_id>/manual-update", ManualProcessManualUpdateView.as_view()),
    path("manual-edit/processes/<str:process_id>/manual-update/", ManualProcessManualUpdateView.as_view(), name="planner-process-manual-update"),
    path("manual-edit/processes/<str:process_id>/edit-status/", ManualProcessEditStatusView.as_view(), name="planner-process-edit-status"),
    path("manual-edit/processes/<str:process_id>", ManualProcessDetailView.as_view()),
    path("manual-edit/processes/<str:process_id>/", ManualProcessDetailView.as_view(), name="planner-process-detail"),

    # Dashboards
    path("dashboards/", DashboardListView.as_view(), name="planner-dashboards"),

    # Suggestions
    path("suggestions/", SuggestionsView.as_view(), name="planner-suggestions"),

    # Upload
    # No-slash aliases on the write routes for the same reason documented on the
    # manual-edit routes above: a POST/DELETE to the bare path triggers Django's
    # APPEND_SLASH 301, which browsers follow as a GET (dropping the body) ->
    # wrong handler / 400. The frontend calls these without a trailing slash.
    path("upload/sessions", UploadSessionListView.as_view()),
    path("upload/sessions/", UploadSessionListView.as_view(), name="planner-upload-session-create"),
    path("upload/sessions/<uuid:session_id>", UploadSessionDetailView.as_view()),
    path("upload/sessions/<uuid:session_id>/", UploadSessionDetailView.as_view(), name="planner-upload-session-detail"),
    path("upload/sessions/<uuid:session_id>/files", UploadSessionFilesView.as_view()),
    path("upload/sessions/<uuid:session_id>/files/", UploadSessionFilesView.as_view(), name="planner-upload-files"),
    path("upload/sessions/<uuid:session_id>/files/<uuid:doc_id>", UploadSessionFileDeleteView.as_view()),
    path("upload/sessions/<uuid:session_id>/files/<uuid:doc_id>/", UploadSessionFileDeleteView.as_view(), name="planner-upload-file-delete"),
    path("upload/sessions/<uuid:session_id>/synthesize", UploadSessionSynthesizeView.as_view()),
    path("upload/sessions/<uuid:session_id>/synthesize/", UploadSessionSynthesizeView.as_view(), name="planner-upload-synthesize"),

    # Agent Recommendation (Reimagination)
    path("agent-recommendation", AgentRecommendationView.as_view()),
    path("agent-recommendation/", AgentRecommendationView.as_view(), name="planner-agent-recommendation"),

    # Export to Orchestrator
    # No-slash aliases for the same APPEND_SLASH-vs-POST reason documented above.
    path("conversations/<uuid:conversation_id>/export-to-orchestrator/preview", ExportToOrchestratorPreviewView.as_view()),
    path("conversations/<uuid:conversation_id>/export-to-orchestrator/preview/", ExportToOrchestratorPreviewView.as_view(), name="planner-export-preview"),
    path("conversations/<uuid:conversation_id>/export-to-orchestrator/confirm", ExportToOrchestratorConfirmView.as_view()),
    path("conversations/<uuid:conversation_id>/export-to-orchestrator/confirm/", ExportToOrchestratorConfirmView.as_view(), name="planner-export-confirm"),
]
