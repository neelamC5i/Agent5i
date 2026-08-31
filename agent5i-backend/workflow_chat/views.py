"""
WorkflowChatView - API view for the workflow builder chat interface.

This view provides a single endpoint for users to interact with the workflow
builder through natural language conversation.
"""

import json
import logging
import uuid
from django.db import models
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

# langfuse tracing
from langfuse import propagate_attributes
from langfuse_client import langfuse

from workflow_chat.services.workflow_agent import execute_workflow_chat
from workflow_chat.services.workflow_service import WorkflowService
from workflow_chat.services.catalog_service import get_workflow_catalog
from administration.models import TokenUsage, UserAccess
from administration.utils import check_model_access

# Import config to expose available models (lazy to avoid circular imports / early Django load)
def _get_available_models(user=None):
    try:
        from hub.config import AZURE_ENDPOINTS, AZURE_AIFOUNDRY_MODELS, BEDROCK_MODELS
        models = []
        # Azure OpenAI / Gemini in AZURE_ENDPOINTS
        for name in AZURE_ENDPOINTS:
            models.append({"id": name, "label": name, "provider": "azure" if "gemini" not in name.lower() else "gemini"})
        # Azure AI Foundry
        for name in AZURE_AIFOUNDRY_MODELS:
            models.append({"id": name, "label": name, "provider": "azure_foundry"})
        # AWS Bedrock
        for name in BEDROCK_MODELS:
            models.append({"id": name, "label": name, "provider": "bedrock"})
        # If a user is provided, filter models based on access restrictions
        if user is not None:
            models = [m for m in models if check_model_access(user, m["id"])]
        return models
    except Exception:
        return [
            {"id": "gpt-4o", "label": "GPT-4o", "provider": "azure"},
            {"id": "gpt-4o-mini", "label": "GPT-4o Mini", "provider": "azure"},
            {"id": "gemini-2.5-pro", "label": "Gemini 2.5 Pro", "provider": "gemini"},
            {"id": "gemini-2.5-flash", "label": "Gemini 2.5 Flash", "provider": "gemini"},
        ]

logger = logging.getLogger(__name__)


class WorkflowChatView(APIView):
    """
    API endpoint for workflow builder chat.
    
    POST /api/workflow-chat/
    
    Request body:
    {
        "message": "Add an agent that searches for company info",
        "workflow": {
            "nodes": [],
            "edges": [],
            "stickyNotes": []
        },
        "chat_history": [
            {"role": "user", "content": "Create a new workflow"},
            {"role": "assistant", "content": "I've created an empty workflow..."}
        ],
        "model": "gpt-5.1-chat"  // optional, defaults to gpt-5.1-chat
    }
    
    Response:
    {
        "status": "success",
        "message": "I've added a Company Research Agent...",
        "workflow": {
            "nodes": [...],
            "edges": [...],
            "stickyNotes": []
        }
    }
    """
    
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        """
        Process a chat message and return the updated workflow.
        """
        try:
            # Extract request data
            message = request.data.get('message', '')
            workflow = request.data.get('workflow', None)
            chat_history = request.data.get('chat_history', [])
            model = request.data.get('model', 'gpt-5.1-chat')

            if not check_model_access(request.user, model):
                return Response(
                    {
                        "status": "error",
                        "message": f"You do not have access to model '{model}'.",
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            # Validate message
            if not message or not message.strip():
                return Response(
                    {
                        "status": "error",
                        "message": "Message is required"
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Initialize empty workflow if not provided
            if workflow is None:
                workflow = WorkflowService.get_empty_workflow()
            
            # Validate workflow structure
            validation = WorkflowService.validate_workflow(workflow)
            if not validation["valid"]:
                return Response(
                    {
                        "status": "error",
                        "message": f"Invalid workflow structure: {', '.join(validation['errors'])}"
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            catalog = get_workflow_catalog(request.user)
            
            # trace API invocation
            session_id = request.data.get("session_id") or str(uuid.uuid4())
            username = request.user.username if request.user.is_authenticated else "Anonymous"
            print("Username: ", username)
            with langfuse.start_as_current_observation(as_type="span", name="WorkflowChat") as span:
                with propagate_attributes(
                    session_id=session_id,
                    user_id=username,
                    metadata={
                        "endpoint": "workflow-chat",
                        "model": model,
                        "user": username,
                        "input_message": message,
                    },
                ):
                    result = execute_workflow_chat(
                        message=message,
                        workflow_json=workflow,
                        chat_history=chat_history,
                        model=model,
                        catalog=catalog,
                        username=username,
                        session_id=session_id,
                        user_id=request.user.id if request.user.is_authenticated else None,
                    )
                    # add result metadata to span
                    span.update(
                        input=message,
                        output=result.get("message", ""),
                        metadata={"success": result.get("success", False)}
                    )
            langfuse.flush()
            
            # Track token usage
            metainfo = result.get("metainfo", {})
            total_tokens = metainfo.get("total_tokens", 0)
            total_cost = metainfo.get("total_cost", 0)
            if total_tokens:
                try:
                    TokenUsage.objects.create(
                        user=request.user,
                        cost=total_cost,
                        token_count=total_tokens,
                        status=result["success"],
                        source="workflow_chat",
                    )
                    UserAccess.objects.filter(user=request.user).update(
                        tokens_used=models.F("tokens_used") + total_tokens,
                        executions_used=models.F("executions_used") + 1,
                    )
                except Exception:
                    logger.warning("Failed to record token usage for workflow chat", exc_info=True)

            if result["success"]:
                return Response(
                    {
                        "status": "success",
                        "message": result["message"],
                        "workflow": result["workflow"],
                        "metainfo": result.get("metainfo", {}),
                        "session_id": session_id
                    },
                    status=status.HTTP_200_OK
                )
            else:
                return Response(
                    {
                        "status": "error",
                        "message": result.get("error", "Unknown error occurred"),
                        "workflow": result["workflow"],
                    },
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR
                )
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {str(e)}")
            return Response(
                {
                    "status": "error",
                    "message": f"Invalid JSON in request: {str(e)}"
                },
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            logger.error(f"Error in workflow chat: {str(e)}", exc_info=True)
            return Response(
                {
                    "status": "error",
                    "message": f"Internal server error: {str(e)}"
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
    
    def get(self, request):
        """
        Return API documentation and available tools/agents from api/tools/ and api/agents/.
        """
        catalog = get_workflow_catalog(request.user)
        return Response(
            {
                "status": "success",
                "message": "Workflow Chat API",
                "documentation": {
                    "endpoint": "POST /api/workflow-chat/",
                    "description": "Build workflows through natural language conversation",
                    "request_body": {
                        "message": "string (required) - Your instruction or question",
                        "workflow": "object (optional) - Current workflow JSON, defaults to empty workflow",
                        "chat_history": "array (optional) - Previous messages for context",
                        "model": "string (optional) - LLM model to use, defaults to gpt-5.1-chat"
                    },
                    "example_messages": [
                        "Create a workflow that researches companies and sends email reports",
                        "Add an agent that searches for company information using Google",
                        "Add a SendEmailTool node to send the results",
                        "Connect node 1 to node 2"
                    ]
                },
                "available_agent_tools": catalog.get("agent_tools", []),
                "available_mcp_tools": catalog.get("mcp_tools", []),
                "available_toolkit_tools": catalog.get("toolkit_tools", []),
                "available_agents": catalog.get("agents", []),
                "available_models": _get_available_models(request.user),
                "default_model": "gpt-5.1-chat"
            },
            status=status.HTTP_200_OK
        )
