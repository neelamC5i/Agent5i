from rest_framework import serializers
from .models import Agent, CustomAgent, CustomSupervisorAgent, CustomSequentialAgent, StatusManagement , ChatHistory
from utils.common import generate_signed_url

class AgentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Agent
        fields = ['id', 'name', 'description', 'input_params', 'output_params']


class CustomAgentSerializer(serializers.ModelSerializer):
    agent_type = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = CustomAgent
        fields = ['id', 'name', 'description', 'system_prompt', 'input_params','guardrails',
                  'output_params', 'created_by', 'created_on', 'is_deleted', 'rules', 'tools',
                  'use_mcp_tools', 'mcp_tools', 'skills', 'status', 'agent_type', 'category', 'image_url']
        read_only_fields = ['created_by', 'agent_type', 'image_url']

    def get_agent_type(self, obj):
        return "custom-agent"

    def get_image_url(self, obj):
        blob_name = obj.blob_name
        if not blob_name:
            return None

        url = generate_signed_url("static", blob_name)
        return url

class CustomSupervisorAgentSerializer(serializers.ModelSerializer):
    agent_type = serializers.SerializerMethodField()

    class Meta:
        model = CustomSupervisorAgent
        fields = ['id', 'name', 'description', 'supervisor_config', 'workers_config',
                  'max_iterations', 'logging_config', 'created_by', 'created_on', 'is_deleted',
                  'status', 'agent_type']
        read_only_fields = ['created_by', 'agent_type']

    def get_agent_type(self, obj):
        return "custom-supervisor"


class CustomSequentialAgentSerializer(serializers.ModelSerializer):
    agent_type = serializers.SerializerMethodField()

    class Meta:
        model = CustomSequentialAgent
        fields = ['id', 'name', 'description', 'nodes_config', 'logging_config',
                  'created_by', 'created_on', 'is_deleted', 'status', 'agent_type']
        read_only_fields = ['created_by', 'agent_type']

    def get_agent_type(self, obj):
        return "custom-sequential"


class StatusManagementSerializer(serializers.ModelSerializer):
    status_changed_by_username = serializers.ReadOnlyField(source='status_changed_by.username')
    agent_name = serializers.ReadOnlyField(source='agent.name', default=None)
    tool_name = serializers.ReadOnlyField(source='tool.name', default=None)

    class Meta:
        model = StatusManagement
        fields = ['id', 'agent', 'agent_name', 'tool', 'tool_name',
                  'status_from', 'status_to', 'status_changed_by',
                  'status_changed_by_username', 'status_changed_on',
                  'comments', 'status_type']
        read_only_fields = ['status_changed_by', 'status_changed_on']


class ChatHistorySerializer(serializers.ModelSerializer):

    class Meta:
        model = ChatHistory
        fields = "__all__"
        read_only_fields = ("id", "user", "created_at")

    def create(self, validated_data):
        validated_data["user"] = self.context["request"].user
        return super().create(validated_data)


class AzureExportSerializer(serializers.Serializer):
    # Required
    endpoint = serializers.URLField(
        help_text=(
            "Foundry project endpoint. "
            "Format: https://<resource>.services.ai.azure.com/api/projects/<project>"
        )
    )

    # Service principal — required
    tenant_id     = serializers.CharField(required=True)
    client_id     = serializers.CharField(required=True)
    client_secret = serializers.CharField(required=True, write_only=True)

    # Optional model override
    model_deployment = serializers.CharField(
        required=False,
        allow_blank=True,
        default="gpt-4o-mini",
        help_text="Azure model deployment name in your Foundry project.",
    )

    def validate(self, data):
        sp_fields = ("tenant_id", "client_id", "client_secret")
        missing = [f for f in sp_fields if not data.get(f)]

        if missing:
            raise serializers.ValidationError(
                f"All three of tenant_id, client_id, and client_secret are required. "
                f"Missing: {', '.join(missing)}."
            )
        return data