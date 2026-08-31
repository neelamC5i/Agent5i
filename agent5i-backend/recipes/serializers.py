from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Recipe, Folder, ExecutionHistory


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email']


class CreateFolderSerializer(serializers.ModelSerializer):

    class Meta:
        model = Folder
        fields = ['id', 'name', 'description', 'created_by']


class FolderSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)

    class Meta:
        model = Folder
        fields = ['id', 'name', 'description', 'created_by']


class RecipeSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    folder = FolderSerializer(read_only=True)

    class Meta:
        model = Recipe
        fields = ['id', 'name', 'description', 'author',
                  'workflow', 'execution_method', 'created_on', 'folder', 'environment', 'modified_on']


LIST_PREVIEW_NODE_LIMIT = 4


class RecipeListSerializer(RecipeSerializer):
    """List/card views only need a workflow preview, not the full graph JSON."""

    def to_representation(self, instance):
        data = super().to_representation(instance)
        wf = data.get('workflow') or {}
        nodes = wf.get('nodes') if isinstance(wf.get('nodes'), list) else []
        preview_nodes = []
        for node in nodes[:LIST_PREVIEW_NODE_LIMIT]:
            if not isinstance(node, dict):
                continue
            node_data = node.get('data') if isinstance(node.get('data'), dict) else {}
            preview_nodes.append({
                'id': node.get('id'),
                'type': node.get('type'),
                'data': {
                    'name': node_data.get('name'),
                    'step': node_data.get('step'),
                    'image_url': node_data.get('image_url'),
                },
            })
        data['workflow'] = {'nodes': preview_nodes, 'total_nodes': len(nodes)}
        return data


class CreateRecipeSerializer(serializers.ModelSerializer):
    author = UserSerializer(read_only=True)
    folder = FolderSerializer(read_only=True)

    class Meta:
        model = Recipe
        fields = ['id', 'name', 'description', 'author',
                  'workflow', 'execution_method', 'created_on', 'folder', 'modified_on']
        read_only_fields = ['id', 'created_on']


class ExecutionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExecutionHistory
        fields = ['id', 'recipe', 'recipe_data', 'status', 'stepwise_status',
                  'error', 'traceback', 'executed_at', 'completed_at', ]
