from rest_framework import serializers
from .models import Tool, AgentTool, MCPTool


class ToolSerializer(serializers.ModelSerializer):
    created_by_username = serializers.ReadOnlyField(source='created_by.username')

    class Meta:
        model = Tool
        fields = ['id', 'name', 'description', 'input_params', 'output_params',
                  'custom_built', 'created_by', 'created_by_username',
                  'created_on', 'is_deleted', 'status']
        read_only_fields = ['created_by', 'created_by_username', 'created_on']


class AgentToolSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentTool
        fields = ['id', 'name','created_by', 'is_deleted']


class MCPToolSerializer(serializers.ModelSerializer):
    class Meta:
        model = MCPTool
        fields = ['id', 'name', 'description', 'input_params', 'output_params', 'created_on', 'is_deleted','created_by']
        read_only_fields = ['created_on']
