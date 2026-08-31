"""
Planner serializers for DRF views.
"""

from rest_framework import serializers

from .models import (
    Conversation,
    Dashboard,
    EmbeddingJob,
    ImplementationPattern,
    ManualProcessVersion,
    ParseJob,
    PromptSuggestion,
    UploadedDocument,
    UploadSession,
)


# ---------------------------------------------------------------------------
# Conversation
# ---------------------------------------------------------------------------


class ConversationSummarySerializer(serializers.ModelSerializer):
    has_blueprint = serializers.SerializerMethodField()
    has_reimagined_blueprint = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "title",
            "domain",
            "is_active",
            "has_blueprint",
            "has_reimagined_blueprint",
            "message_count",
            "created_at",
            "updated_at",
            "last_message_at",
            "last_edited_at",
            "last_reimagined_at",
        ]

    def get_has_blueprint(self, obj):
        return obj.current_blueprint is not None

    def get_has_reimagined_blueprint(self, obj):
        return obj.reimagined_blueprint is not None

    def get_message_count(self, obj):
        return len(obj.messages) if obj.messages else 0


class ConversationDetailSerializer(serializers.ModelSerializer):
    # Recompute the gating/completion stats from the authoritative
    # conversation_state so the conversation-detail load surfaces the gate the
    # same way the chat-turn response does (final_output.stats). Without this,
    # the upload landing — which only ever hits this endpoint, never a chat
    # response — left the client without a stats block and defaulted the
    # "Enhance the process map" button to enabled even when the buckets are
    # below the 50% gate. Reuses get_completion_status / _build_stats so there
    # is a single source of truth for the gating contract.
    stats = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "title",
            "domain",
            "is_active",
            "messages",
            "current_blueprint",
            "reimagined_blueprint",
            "conversation_state",
            "stats",
            "created_at",
            "updated_at",
            "last_message_at",
            "last_edited_at",
            "last_reimagined_at",
        ]

    def get_stats(self, obj):
        cs = obj.conversation_state or {}
        if not cs:
            return None

        # Cache the computed stats on the model instance so repeated
        # serialization within one request (notably the many=True list path)
        # doesn't recompute generation gating once per row.
        cached = getattr(obj, "_stats_cache", None)
        if cached is not None:
            return cached

        from planner.services.chat_graph.io_nodes import _build_stats
        from planner.services.chat_graph.state import compute_generation_gating

        result = _build_stats(cs, compute_generation_gating(cs))
        obj._stats_cache = result
        return result


class ConversationUpdateSerializer(serializers.Serializer):
    """Partial-update payload for PATCH /conversations/{id}."""

    title = serializers.CharField(max_length=255, required=False, allow_blank=True)
    current_blueprint = serializers.JSONField(required=False)

    def validate_current_blueprint(self, value):
        if value is None:
            return value
        if not isinstance(value, dict):
            raise serializers.ValidationError("current_blueprint must be a JSON object")
        nodes = value.get("nodes")
        edges = value.get("edges")
        if nodes is not None and not isinstance(nodes, list):
            raise serializers.ValidationError("current_blueprint.nodes must be a list")
        if edges is not None and not isinstance(edges, list):
            raise serializers.ValidationError("current_blueprint.edges must be a list")
        if isinstance(nodes, list) and len(nodes) > 500:
            raise serializers.ValidationError("current_blueprint.nodes exceeds maximum of 500")
        if isinstance(edges, list) and len(edges) > 1500:
            raise serializers.ValidationError("current_blueprint.edges exceeds maximum of 1500")
        return value

    def validate(self, attrs):
        if not attrs.get("title") and "current_blueprint" not in attrs:
            raise serializers.ValidationError("No fields to update")
        return attrs


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField()
    domain = serializers.CharField(required=False, default="", allow_blank=True)
    force_generate = serializers.BooleanField(required=False, default=False)
    force_reimagine = serializers.BooleanField(required=False, default=False)
    current_blueprint = serializers.JSONField(required=False, default=None)
    blueprint_id = serializers.CharField(required=False, default=None, allow_null=True)
    expected_version = serializers.IntegerField(required=False, default=None, allow_null=True)
    conversation_id = serializers.UUIDField(required=False, default=None, allow_null=True)


# ---------------------------------------------------------------------------
# Manual Edit (Process Versions)
# ---------------------------------------------------------------------------


class ProcessNodeSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField(required=False, allow_blank=True, default="")
    label = serializers.CharField(required=False, allow_blank=True, default="")
    description = serializers.CharField(required=False, allow_blank=True, default="")
    type = serializers.CharField(required=False, default="task")
    kind = serializers.CharField(required=False, allow_null=True, default=None)
    swimlane = serializers.CharField(required=False, allow_null=True, default=None)
    decision_point = serializers.BooleanField(required=False, default=False)
    conditions = serializers.DictField(required=False, allow_null=True, default=None)

    def to_internal_value(self, data):
        # A plain Serializer strips unknown keys, and `Meta.extra_kwargs =
        # {"allow_extra_fields": True}` (the previous approach) is a
        # ModelSerializer-only option that DRF silently ignores here. LLM-
        # generated nodes carry extra keys we want to preserve, so pass through
        # any field not declared above.
        validated = super().to_internal_value(data)
        if isinstance(data, dict):
            for key, value in data.items():
                if key not in self.fields:
                    validated[key] = value
        return validated


class ProcessEdgeSerializer(serializers.Serializer):
    source = serializers.CharField()
    target = serializers.CharField()
    id = serializers.CharField(required=False, default="")
    label = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)
    condition = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None)


class DefaultProcessCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    nodes = serializers.ListField(child=serializers.DictField())
    edges = serializers.ListField(child=serializers.DictField())
    generated_by = serializers.CharField(default="LLM")
    conversation_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class ProcessCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    nodes = serializers.ListField(child=serializers.DictField())
    edges = serializers.ListField(child=serializers.DictField())
    edit_metadata = serializers.DictField(required=False, allow_null=True, default=None)
    chart_id = serializers.CharField(required=False, allow_blank=True, default="")
    derived_from = serializers.CharField(required=False, allow_blank=True, default="")
    conversation_id = serializers.UUIDField(required=False, allow_null=True, default=None)


class ManualUpdateSerializer(serializers.Serializer):
    nodes = serializers.ListField(child=serializers.DictField())
    edges = serializers.ListField(child=serializers.DictField())
    edit_type = serializers.CharField(default="MANUAL")
    edit_metadata = serializers.DictField(required=False, allow_null=True, default=None)


class RevertRequestSerializer(serializers.Serializer):
    chart_id = serializers.CharField()
    revert_reason = serializers.CharField(default="REVERT_TO_DEFAULT")


class ManualProcessVersionSerializer(serializers.ModelSerializer):
    created_by = serializers.CharField(source="created_by_name", read_only=True)
    edited_by = serializers.CharField(source="edited_by_name", read_only=True)

    class Meta:
        model = ManualProcessVersion
        fields = [
            "id",
            "name",
            "description",
            "domain",
            "nodes",
            "edges",
            "created_by",
            "edited_by",
            "created_at",
            "updated_at",
            "chart_id",
            "process_type",
            "derived_from",
            "previous_version",
            "immutable",
            "generated_by",
            "edit_metadata",
        ]


class ManualProcessSummarySerializer(serializers.ModelSerializer):
    created_by = serializers.CharField(source="created_by_name", read_only=True)

    class Meta:
        model = ManualProcessVersion
        fields = [
            "id",
            "name",
            "created_at",
            "domain",
            "created_by",
            "chart_id",
            "process_type",
            "derived_from",
        ]


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


class DashboardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dashboard
        fields = ["id", "name", "brand", "country", "department", "created_at"]


# ---------------------------------------------------------------------------
# Suggestions
# ---------------------------------------------------------------------------


class PromptSuggestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromptSuggestion
        fields = ["id", "title", "description", "prompt_text", "created_at"]


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------


class UploadSessionCreateSerializer(serializers.Serializer):
    domain = serializers.CharField(required=False, allow_blank=True, default="")


class UploadedDocumentSerializer(serializers.ModelSerializer):
    display_filename = serializers.SerializerMethodField()
    summary = serializers.SerializerMethodField()

    class Meta:
        model = UploadedDocument
        fields = [
            "id",
            "filename",
            "display_filename",
            "doc_type",
            "mime_type",
            "size_bytes",
            "status",
            "parse_error",
            "summary",
            "created_at",
            "updated_at",
            "parsed_at",
        ]

    def get_display_filename(self, obj):
        if obj.extracted and isinstance(obj.extracted, dict):
            name = obj.extracted.get("process_name", "").strip()
            if name:
                return name
        return obj.filename

    def get_summary(self, obj):
        if obj.extracted and isinstance(obj.extracted, dict):
            return obj.extracted.get("summary")
        return None


class UploadSessionSerializer(serializers.ModelSerializer):
    documents = UploadedDocumentSerializer(many=True, read_only=True)

    class Meta:
        model = UploadSession
        fields = [
            "id",
            "status",
            "domain",
            "conversation",
            "error",
            "documents",
            "created_at",
            "updated_at",
            "synthesized_at",
        ]


class SynthesizeResponseSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    conversation_id = serializers.UUIDField()
    blueprint_node_count = serializers.IntegerField()
    blueprint_edge_count = serializers.IntegerField()
    clarifications_pending = serializers.IntegerField()
    first_clarification = serializers.CharField(allow_null=True, default=None)


# ---------------------------------------------------------------------------
# Agent Recommendation (Reimagination)
# ---------------------------------------------------------------------------


class AgentRecommendationSerializer(serializers.Serializer):
    id = serializers.CharField()
    name = serializers.CharField()
    version = serializers.IntegerField()
    nodes = serializers.ListField(child=serializers.DictField())
    edges = serializers.ListField(child=serializers.DictField())
    conversation_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    domain = serializers.CharField()


# --- Response serializers (mirror OLD WorkflowSchema / AgentRecommendationResponse) ---

_LEGACY_NODE_TYPE_MAP = {
    "task": "default",
    "start": "input",
    "end": "output",
    "subprocess": "default",
}


class WorkflowNodeSerializer(serializers.Serializer):
    """Mirrors OLD schemas/agent_recommendation.py Node."""

    id = serializers.CharField()
    name = serializers.CharField()
    label = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    type = serializers.CharField()
    kind = serializers.CharField(required=False, allow_null=True, default=None)
    swimlane = serializers.CharField(required=False, allow_null=True, default=None)
    decision_point = serializers.BooleanField(required=False, default=False)
    conditions = serializers.DictField(required=False, allow_null=True, default=None)
    position = serializers.DictField()
    performed_task_from_asis = serializers.CharField(
        required=False, allow_null=True, allow_blank=True, default=None
    )

    def to_internal_value(self, data):
        # Normalise legacy node types (task/start/end/subprocess) like OLD Node.
        if isinstance(data, dict):
            data = dict(data)
            raw_type = str(data.get("type") or "").strip()
            mapped = _LEGACY_NODE_TYPE_MAP.get(raw_type.lower())
            if mapped:
                data["type"] = mapped
                if raw_type.lower() == "subprocess" and not data.get("kind"):
                    data["kind"] = "subprocess"
        return super().to_internal_value(data)


class WorkflowEdgeSerializer(serializers.Serializer):
    """Mirrors OLD schemas/agent_recommendation.py Edge."""

    id = serializers.CharField()
    source = serializers.CharField()
    target = serializers.CharField()
    label = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)
    condition = serializers.CharField(required=False, allow_null=True, allow_blank=True, default=None)


class WorkflowSchemaSerializer(serializers.Serializer):
    """Mirrors OLD WorkflowSchema / AgentRecommendationResponse — the
    ``structured_output`` payload returned by AgentRecommendationView."""

    id = serializers.CharField()
    name = serializers.CharField()
    version = serializers.IntegerField(min_value=1)
    nodes = WorkflowNodeSerializer(many=True)
    edges = WorkflowEdgeSerializer(many=True)
    rationale = serializers.CharField(allow_blank=True)


# ---------------------------------------------------------------------------
# Export to Orchestrator
# ---------------------------------------------------------------------------


class CatalogOverrideSerializer(serializers.Serializer):
    kind = serializers.CharField()
    name = serializers.CharField()


class ExportToOrchestratorPreviewRequestSerializer(serializers.Serializer):
    catalog_overrides = serializers.DictField(
        child=CatalogOverrideSerializer(), required=False, default=dict
    )


class ExportToOrchestratorConfirmRequestSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    folder = serializers.CharField(required=False, allow_null=True, default=None)
    catalog_overrides = serializers.DictField(
        child=CatalogOverrideSerializer(), required=False, default=dict
    )
