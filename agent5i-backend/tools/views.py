import os
import requests
from django.db import models
import logging
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

from django.shortcuts import get_object_or_404, redirect
from django.core import signing
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import *
from .serializers import ToolSerializer, AgentToolSerializer, MCPToolSerializer
from agents.models import StatusManagement
from agents.serializers import StatusManagementSerializer
from utils.common import generate_signed_url
from user_files.tool_enrichment import apply_vault_tool_enrichment_to_serialized_tool
from django.contrib.auth.models import User, Group
from config.settings import CUSTOM_TOOL_SERVICE_URL
from pathlib import Path
from .services import get_valid_access_token

logger = logging.getLogger(__name__)


def _sanitize_return_path(return_url: str) -> str:
    """Allow only relative in-app paths for post-auth redirects."""
    if not return_url:
        return '/home'

    parsed = urlsplit(return_url)
    if parsed.scheme or parsed.netloc:
        return '/home'

    path = parsed.path or '/home'
    if not path.startswith('/'):
        path = f'/{path}'

    return urlunsplit(('', '', path, parsed.query, ''))


def _build_frontend_base_url() -> str:
    frontend_host = os.environ.get("FRONTEND_HOST", "").strip().rstrip('/')
    if not frontend_host:
        raise ValueError("FRONTEND_HOST is missing")

    if frontend_host.startswith('http://') or frontend_host.startswith('https://'):
        parsed = urlsplit(frontend_host)
        if not parsed.netloc:
            raise ValueError("FRONTEND_HOST is invalid")
        return f"{parsed.scheme}://{parsed.netloc}"

    return f"https://{frontend_host}"


def _append_query_params(url: str, params: dict) -> str:
    parsed = urlsplit(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.update(params)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query), ''))



class ToolList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tools = Tool.objects.filter(
            # Either not custom_built OR (custom_built AND approved status)
            models.Q(custom_built=False) |
            models.Q(custom_built=True, status='approved')
        )
        serialized_tools = ToolSerializer(tools, many=True).data
        for tool in serialized_tools:
            tool["image_url"] = generate_signed_url(
                "static", f'{tool["name"]}.png')
            apply_vault_tool_enrichment_to_serialized_tool(tool, request.user.id)

        return Response(serialized_tools, status=status.HTTP_200_OK)


class AgentToolList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        agent_tools = AgentTool.objects.all()
        user_id = request.user.id

        agent_tools = AgentTool.objects.filter(
            is_deleted=False
        ).filter(
            # Filter by user access: either created_by contains 0 (visible to all) or contains current user's ID
            models.Q(created_by__contains=0) | models.Q(created_by__contains=user_id)
        )


        serialized_agent_tools = AgentToolSerializer(
            agent_tools, many=True).data
        return Response(serialized_agent_tools, status=status.HTTP_200_OK)


class AgentToolManagementView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, pk):
        """Get agent tool details (staff only)"""
        if not request.user.is_staff:
            return Response(
                {"error": "Only staff can access agent tool details"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        agent_tool = get_object_or_404(AgentTool, pk=pk)
        serializer = AgentToolSerializer(agent_tool)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    def put(self, request, pk):
        """Update agent tool visibility (staff only)"""
        if not request.user.is_staff:
            return Response(
                {"error": "Only staff can manage agent tool visibility"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        agent_tool = get_object_or_404(AgentTool, pk=pk)
        
        created_by = request.data.get('created_by', [0])
        if not isinstance(created_by, list):
            return Response(
            {"error": "created_by must be a list of user IDs"},
            status=status.HTTP_400_BAD_REQUEST
        )
    
        if created_by != [0]:
            invalid_users = []
            for user_id in created_by:
                if not isinstance(user_id, int) or not User.objects.filter(id=user_id).exists():
                    invalid_users.append(user_id)
            
            if invalid_users:
                return Response(
                    {"error": f"Invalid user IDs: {invalid_users}"},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        if not created_by:
            created_by = [0]
            
        agent_tool.created_by = created_by
        agent_tool.save()
        
        serializer = AgentToolSerializer(agent_tool)
        return Response(serializer.data, status=status.HTTP_200_OK)

class CustomToolView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        user = request.user
        if pk:
            # Get single tool
            tool = get_object_or_404(Tool, pk=pk)
            serializer = ToolSerializer(tool)
            tool_data = serializer.data

            # Fetch the specific tool code from the microservice
            try:
                microservice_url = f'{CUSTOM_TOOL_SERVICE_URL}/fetch_specific_tool'
                response = requests.post(
                    microservice_url,
                    headers={
                        'Accept': 'application/json',
                        'Content-Type': 'application/json'
                    },
                    json={
                        'tool_name': tool.name,
                        'user_id': str(user.id)
                    }
                )

                if response.status_code == 200:
                    tool_data_response = response.json()
                    # parsing through response structure response -> data -> tool -> code
                    data = tool_data_response["data"]  # get data
                    if data != {}:  # if data is not empty
                        tool_data['code'] = data["tool"].get(
                            'code', '')  # get the code
                        tool_data['input_params'] = data["tool"].get(
                            'required_inputs', [])  # get the inputs
                    else:  # if data is empty
                        tool_data['code'] = ""  # set code as empty
                        # set input params as empty
                        tool_data['input_params'] = []
            except Exception as e:
                # Log the error but don't fail the API response
                print(f"Error fetching tool code from microservice: {str(e)}")

            return Response(tool_data, status=status.HTTP_200_OK)
        else:
            # Get all tools with filters
            status_filter = request.query_params.get('status', None)
            filters = {
                'custom_built': True,
                'is_deleted': False
            }

            # Add created_by filter if not staff user
            if not user.is_staff:
                filters['created_by'] = user

            # Handle status filter
            if status_filter:
                # Handle comma-separated status values
                status_values = status_filter.split(',')
                if len(status_values) > 1:
                    filters['status__in'] = status_values
                else:
                    filters['status'] = status_filter

            tools = Tool.objects.filter(**filters)
            serializer = ToolSerializer(tools, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        user = request.user
        data = request.data.copy()
        data['created_by'] = user.id
        data['custom_built'] = True

        serializer = ToolSerializer(data=data)
        if serializer.is_valid():
            tool = serializer.save(created_by=user)

            # Update the microservice
            try:
                microservice_url = f'{CUSTOM_TOOL_SERVICE_URL}/store_tool'

                payload = {
                    "code": data.get('code', ''),
                    "tool_name": tool.name,
                    "required_inputs": data.get('input_params', []),
                    "user_id": str(user.id),
                }

                response = requests.post(
                    microservice_url,
                    headers={
                        'Content-Type': 'application/json'
                    },
                    json=payload
                )

                # Log the response status (optional)
                if response.status_code != 200:
                    print(
                        f"Microservice update failed with status {response.status_code}: {response.text}")
            except Exception as e:
                # Log the error but don't fail the API response
                print(f"Error updating microservice: {str(e)}")

            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, pk):
        tool = get_object_or_404(Tool, pk=pk)

        # Check if user is the creator of the tool or is staff
        if tool.created_by != request.user and not request.user.is_staff:
            return Response({"error": "You don't have permission to edit this tool"},
                            status=status.HTTP_403_FORBIDDEN)

        # Get the original status to check if it's being updated
        original_status = tool.status

        serializer = ToolSerializer(tool, data=request.data, partial=True)
        if serializer.is_valid():
            updated_tool = serializer.save()

            # If status was updated, create a record in StatusManagement
            if 'status' in request.data and original_status != updated_tool.status:
                StatusManagement.objects.create(
                    agent=None,  # No agent associated
                    status_from=original_status,
                    status_to=updated_tool.status,
                    status_changed_by=request.user,
                    comments=f"Tool status updated from {original_status} to {updated_tool.status} via API",
                    status_type='tool'
                )

            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        tool = get_object_or_404(Tool, pk=pk)

        # Check if user is the creator of the tool or is staff
        if tool.created_by != request.user and not request.user.is_staff:
            return Response({"error": "You don't have permission to delete this tool"},
                            status=status.HTTP_403_FORBIDDEN)

        tool.is_deleted = True
        tool.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffCustomToolView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # Check if user is staff
        if not user.is_staff:
            return Response(
                {"error": "You must be a staff member to access this API"},
                status=status.HTTP_403_FORBIDDEN
            )

        # Get the user's group
        try:
            user_group = Group.objects.get(user=user)
        except Group.DoesNotExist:
            return Response(
                {"error": "User is not assigned to any group"},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Get all users in the same group
        users_in_group = User.objects.filter(groups=user_group)

        # Build filters
        filters = {
            'created_by__in': users_in_group,
            'custom_built': True,
            'is_deleted': False
        }

        # Handle status filter
        status_filter = request.query_params.get('status', None)
        if status_filter:
            # Handle comma-separated status values
            status_values = status_filter.split(',')
            if len(status_values) > 1:
                filters['status__in'] = status_values
            else:
                filters['status'] = status_filter

        # Get custom tools
        custom_tools = Tool.objects.filter(**filters)
        serializer = ToolSerializer(custom_tools, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)


class ToolCommentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, tool_id=None):
        """
        Get all comments for a specific tool.
        """
        if not tool_id:
            return Response({"error": "Tool ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if tool exists
        tool = get_object_or_404(Tool, pk=tool_id)

        # Get all management records (comments) for this tool
        comments = StatusManagement.objects.filter(
            status_type='tool',
            tool=tool
        ).order_by('-status_changed_on')

        serializer = StatusManagementSerializer(comments, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, tool_id=None):
        """
        Create a new comment for a specific tool.
        """
        if not tool_id:
            return Response({"error": "Tool ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if tool exists
        tool = get_object_or_404(Tool, pk=tool_id)

        # Prepare data for serializer
        data = request.data.copy()
        data['tool'] = tool.id
        data['status_changed_by'] = request.user.id
        data['status_type'] = 'tool'

        # Default to current status if not provided
        if 'status_from' not in data:
            data['status_from'] = tool.status

        # If status_to is provided and different from current status, update tool status
        if 'status_to' in data and data['status_to'] != tool.status:
            tool.status = data['status_to']
            tool.save()

        serializer = StatusManagementSerializer(data=data)
        if serializer.is_valid():
            serializer.save(status_changed_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class GenerateCodeView(APIView):
    """
    API view for generating code based on user messages.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        Generate code based on user messages.

        Expected request format:
        {
            "code": null or existing code string,
            "messages": [
                {"role": "user", "content": "message content", "type": "text"},
                ...
            ]
        }
        """
        # Extract data from request
        code = request.data.get('code')
        messages = request.data.get('messages', [])

        if not messages:
            return Response(
                {"error": "Messages are required for code generation"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Forward the request to the tool builder service
            response = requests.post(
                f'{CUSTOM_TOOL_SERVICE_URL}/gen_code',
                headers={'Content-Type': 'application/json'},
                json=request.data
            )

            # Return the response from the tool builder service
            return Response(
                response.json(),
                status=response.status_code
            )
        except Exception as e:
            return Response(
                {"error": f"Failed to generate code: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ExecuteCodeView(APIView):
    """
    API view for executing generated code with optional file inputs.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """
        Execute generated code with optional file inputs.

        Expected multipart/form-data request with:
        - generated_code: The code to execute
        - venv_name (optional): Virtual environment name
        - text_inputs (optional): JSON string of input values for prompts
        - files (optional): Any files needed for execution
        """
        try:
            # Prepare files for forwarding
            files = {}
            for file_key, file_obj in request.FILES.items():
                files[file_key] = (
                    file_obj.name, file_obj.read(), file_obj.content_type)

            # Forward the request to the tool builder service
            response = requests.post(
                f'{CUSTOM_TOOL_SERVICE_URL}/run-code-with-files',
                data={
                    k: v for k, v in request.POST.items()
                },
                files=files
            )

            # Return the response from the tool builder service
            return Response(
                response.json() if response.headers.get(
                    'content-type') == 'application/json' else {'result': response.text},
                status=response.status_code
            )
        except Exception as e:
            return Response(
                {"error": f"Failed to execute code: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class MCPToolList(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """List all MCP tools"""
        user_id = request.user.id

        mcp_tools = MCPTool.objects.filter(
            is_deleted=False
        ).filter(
            # Filter by user access: either created_by contains 0 (visible to all) or contains current user's ID
            models.Q(created_by__contains=0) | models.Q(created_by__contains=user_id)
        )
        serializer = MCPToolSerializer(mcp_tools, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class MCPToolManagementView(APIView):
    permission_classes = [IsAuthenticated]
    
    def put(self, request, pk):
        """Update MCP tool visibility (staff only)"""
        if not request.user.is_staff:
            return Response(
                {"error": "Only staff can manage MCP tool visibility"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        mcp_tool = get_object_or_404(MCPTool, pk=pk)
        created_by = request.data.get('created_by', [0])
        
        if not isinstance(created_by, list):
            return Response(
                {"error": "created_by must be a list of user IDs"},
                status=status.HTTP_400_BAD_REQUEST
            )    
        if created_by != [0]:
            invalid_users = []
            for user_id in created_by:
                if not isinstance(user_id, int) or not User.objects.filter(id=user_id).exists():
                        invalid_users.append(user_id)
                
            if invalid_users:
                    return Response(
                        {"error": f"Invalid user IDs: {invalid_users}"},
                        status=status.HTTP_400_BAD_REQUEST
                    )
            
        if not created_by:
                created_by = [0]
                
        mcp_tool.created_by = created_by
        mcp_tool.save()
        
        serializer = MCPToolSerializer(mcp_tool)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    def get(self, request, pk):
            """Get MCP tool details (staff only)"""
            if not request.user.is_staff:
                return Response(
                    {"error": "Only staff can access MCP tool details"},
                    status=status.HTTP_403_FORBIDDEN
                )
            
            mcp_tool = get_object_or_404(MCPTool, pk=pk)
            serializer = MCPToolSerializer(mcp_tool)
            return Response(serializer.data, status=status.HTTP_200_OK)
        
class StaffAgentToolView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """List all agent tools for staff management"""
        if not request.user.is_staff:
            return Response(
                {"error": "Only staff can access this endpoint"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get all agent tools (including those with restricted visibility)
        agent_tools = AgentTool.objects.filter(is_deleted=False)
        serializer = AgentToolSerializer(agent_tools, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

class StaffMCPToolView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        """List all MCP tools for staff management"""
        if not request.user.is_staff:
            return Response(
                {"error": "Only staff can access this endpoint"},
                status=status.HTTP_403_FORBIDDEN
            )
        
        # Get all MCP tools (including those with restricted visibility)
        mcp_tools = MCPTool.objects.filter(is_deleted=False)
        serializer = MCPToolSerializer(mcp_tools, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class SkillList(APIView):
    """List all available Agent Skills by scanning hub/core/skills/ SKILL.md files."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from hub.utils.skill_utils import discover_skills

        skills = discover_skills()
        result = [
            {
                "name": dir_name,
                "display_name": meta["name"],
                "description": meta["description"],
            }
            for dir_name, meta in skills.items()
        ]
        return Response(result, status=status.HTTP_200_OK)
    

class GetOutlookAuthURLView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """Where the frontend wants the user to go after connecting"""
        tenant_id = os.environ.get("OUTLOOK_TENANT_ID")
        client_id = os.environ.get("OUTLOOK_CLIENT_ID")
        redirect_uri = os.environ.get("OUTLOOK_REDIRECT_URI")
        
        if not tenant_id or not client_id or not redirect_uri:
            return Response({"error": "Outlook OAuth configuration is missing."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return_url = _sanitize_return_path(request.GET.get('return_url', '/home'))
        
        state_data = {
            'user_id': request.user.id,
            'return_url': return_url
        }
         
        # This turns {"user_id": 5} into a secure string like "eyJ1aWQiOjV9:1xyz:signature123". This is done to redirect user to the correct URL after connecting.
        secure_state = signing.dumps(state_data)

        # 3. Build the Microsoft URL
        auth_params = {
            'client_id': client_id,
            'response_type': 'code',
            'redirect_uri': redirect_uri,
            'response_mode': 'query',
            'scope': 'openid profile offline_access User.Read Mail.ReadWrite',
            'state': secure_state,
        }
        auth_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/authorize?{urlencode(auth_params)}"

        return Response({"auth_url": auth_url})


class OutlookOAuthCallbackView(APIView):
    # Allow Microsoft's unauthenticated browser redirect to hit this view
    permission_classes = [AllowAny]

    def get(self, request):
        code = request.GET.get('code')
        secure_state = request.GET.get('state')
        error = request.GET.get('error')
        error_description = request.GET.get('error_description')

        logger.info(
            "Outlook OAuth callback received: has_code=%s has_state=%s error=%s",
            bool(code),
            bool(secure_state),
            error or "",
        )

        tenant_id = os.environ.get("OUTLOOK_TENANT_ID")
        client_id = os.environ.get("OUTLOOK_CLIENT_ID")
        client_secret = os.environ.get("OUTLOOK_CLIENT_SECRET")
        redirect_uri = os.environ.get("OUTLOOK_REDIRECT_URI")
        
        if not tenant_id or not client_id or not client_secret or not redirect_uri:
            logger.error("Outlook OAuth callback failed: missing OAuth configuration")
            return Response({"error": "Outlook OAuth configuration is missing."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        try:
            base_frontend_url = _build_frontend_base_url()
        except ValueError:
            logger.error("Outlook OAuth callback failed: invalid FRONTEND_HOST configuration")
            return Response({"error": "Frontend configuration is missing or invalid."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        if error:
            logger.warning(
                "OAuth Error from Microsoft: error=%s description=%s",
                error,
                (error_description or "")[:300],
            )
            return redirect(_append_query_params(base_frontend_url, {'status': 'error', 'message': 'auth_canceled'}))
            
        if not code or not secure_state:
            logger.warning("Outlook OAuth callback missing parameters: has_code=%s has_state=%s", bool(code), bool(secure_state))
            return redirect(_append_query_params(base_frontend_url, {'status': 'error', 'message': 'missing_parameters'}))

        # Unpack and verify the secure state
        try:
            # max_age=3600 means this login attempt expires after 1 hour
            state_data = signing.loads(secure_state, max_age=3600)
            user_id = state_data.get('user_id')
            return_url = _sanitize_return_path(state_data.get('return_url', '/home'))
            redirect_target = f"{base_frontend_url}{return_url}"
            logger.info("Outlook OAuth state validated for user_id=%s return_url=%s", user_id, return_url)

        except signing.SignatureExpired:
            logger.warning("Outlook OAuth callback rejected: state signature expired")
            return redirect(_append_query_params(f"{base_frontend_url}/home", {'status': 'error', 'message': 'login_timeout'}))
        except signing.BadSignature:
            logger.warning("Outlook OAuth callback rejected: invalid state signature")
            return redirect(_append_query_params(f"{base_frontend_url}/home", {'status': 'error', 'message': 'security_violation'}))

        # Fetch the verified user
        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            logger.warning("Outlook OAuth callback user lookup failed for user_id=%s", user_id)
            return redirect(_append_query_params(redirect_target, {'status': 'error', 'message': 'invalid_user'}))

        # 4. Exchange the code for tokens
        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        token_data = {
            'client_id': client_id,
            'client_secret': client_secret,
            'code': code,
            'redirect_uri': redirect_uri, 
            'grant_type': 'authorization_code',
        }
        logger.info("Outlook OAuth token exchange started for user_id=%s", user_id)

        try:
            token_response = requests.post(token_url, data=token_data, timeout=15)
        except requests.RequestException:
            logger.exception("Token exchange request failed for user_id=%s", user_id)
            return redirect(_append_query_params(redirect_target, {'status': 'error', 'message': 'token_exchange_request_failed'}))
        
        if not token_response.ok:
            logger.error(
                "Token exchange failed for user_id=%s status_code=%s response=%s",
                user_id,
                token_response.status_code,
                token_response.text[:500],
            )
            return redirect(_append_query_params(redirect_target, {'status': 'error', 'message': 'token_exchange_failed'}))

        tokens = token_response.json()
        access_token = tokens.get('access_token')
        refresh_token = tokens.get('refresh_token')
        expires_in = tokens.get('expires_in', 3599)
        scopes = tokens.get('scope', '')

        if not access_token or not refresh_token:
            logger.error(
                "Token response missing required fields for user_id=%s: response=%s",
                user_id,
                token_response.text[:500],
            )
            return redirect(_append_query_params(redirect_target, {'status': 'error', 'message': 'invalid_token_response'}))

        try:
            expires_in = int(expires_in)
        except (TypeError, ValueError):
            expires_in = 3599

        # Calculate exact expiration time
        expires_at = timezone.now() + timezone.timedelta(seconds=expires_in)

        # Fetch the user's Outlook email address
        try:
            graph_response = requests.get(
                'https://graph.microsoft.com/v1.0/me',
                headers={'Authorization': f'Bearer {access_token}'},
                timeout=15
            )
        except requests.RequestException:
            graph_response = None
            logger.exception("Failed to fetch user profile from Graph API for user_id=%s", user_id)
        
        account_email = ""
        if graph_response and graph_response.ok:
            graph_data = graph_response.json()
            account_email = graph_data.get('mail') or graph_data.get('userPrincipalName', '')
            logger.info("Graph profile fetched for user_id=%s", user_id)
        else:
            status_code = graph_response.status_code if graph_response is not None else None
            logger.warning("Failed to fetch user profile from Graph API for user_id=%s status_code=%s", user_id, status_code)

        # Save/update one active credential row per user to avoid stale token selection.
        credential_qs = OutlookCredential.objects.filter(user=user).order_by('-updated_at', '-id')
        credential = credential_qs.first()
        effective_account_email = account_email or (credential.account_email if credential else "")

        if credential:
            credential.account_email = effective_account_email
            credential.access_token = access_token
            credential.refresh_token = refresh_token
            credential.expires_at = expires_at
            credential.scopes = scopes
            credential.save(update_fields=['account_email', 'access_token', 'refresh_token', 'expires_at', 'scopes', 'updated_at'])

            stale_ids = list(credential_qs.values_list('id', flat=True)[1:])
            if stale_ids:
                OutlookCredential.objects.filter(id__in=stale_ids).delete()
            logger.info(
                "Outlook credential updated for user_id=%s credential_id=%s stale_deleted=%s",
                user_id,
                credential.id,
                len(stale_ids),
            )
        else:
            credential = OutlookCredential.objects.create(
                user=user,
                account_email=effective_account_email,
                access_token=access_token,
                refresh_token=refresh_token,
                expires_at=expires_at,
                scopes=scopes
            )
            logger.info("Outlook credential created for user_id=%s credential_id=%s", user_id, credential.id)

        # The Final Redirect back to your frontend
        logger.info("Outlook OAuth callback completed successfully for user_id=%s", user_id)
        return redirect(_append_query_params(redirect_target, {'status': 'success'}))

class ConnectorsStatusView(APIView):
    """Return connector status for the authenticated user. Currently outlook only."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        credentials = OutlookCredential.objects.filter(user=request.user).order_by('-updated_at')

        if not credentials.exists():
            return Response(
                [{
                    "connector": "outlook",
                    "connected": False,
                    "requires_reconnect": True,
                    "status": "not_connected",
                    "message": "No Outlook account connected.",
                }],
                status=status.HTTP_200_OK,
            )

        latest_credential = credentials.first()

        # Attempt token refresh before deciding reconnect is required.
        try:
            get_valid_access_token(latest_credential)
            latest_credential.refresh_from_db(fields=['account_email', 'expires_at'])
            return Response(
                [{
                    "connector": "outlook",
                    "connected": True,
                    "requires_reconnect": False,
                    "status": "connected",
                    "account_email": latest_credential.account_email,
                    "expires_at": latest_credential.expires_at,
                }],
                status=status.HTTP_200_OK,
            )
        except Exception as exc:
            logger.warning(
                "Outlook connector status refresh failed for user_id=%s: %s",
                request.user.id,
                str(exc),
            )

        return Response(
            [{
                "connector": "outlook",
                "connected": False,
                "requires_reconnect": True,
                "status": "token_expired",
                "account_email": latest_credential.account_email,
                "expires_at": latest_credential.expires_at,
                "message": "Outlook token is expired. Please reconnect.",
            }],
            status=status.HTTP_200_OK,
        )