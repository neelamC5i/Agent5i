import json
import os
from pathlib import Path
from sqlalchemy import create_engine, text

from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from langchain_core.messages import HumanMessage, AIMessage
from langfuse_client import langfuse

from .models import Category, Agent, CustomAgent, CustomSupervisorAgent, CustomSequentialAgent, AllowedAgents, StatusManagement, Tool, ChatHistory
from administration.models import TokenUsage, UserAccess
from .serializers import CustomAgentSerializer, CustomSupervisorAgentSerializer, CustomSequentialAgentSerializer, StatusManagementSerializer, AzureExportSerializer
from .services import execute_agent, stream_agent, generate_recipe, ALLOWED_MIME_TYPES, export_agent
from .upload_utils import (
    apply_file_paths_to_metadata,
    assert_paths_owned_by_user,
    augment_user_input_with_file_paths,
    enrich_input_params_with_file_paths,
    file_names_from_paths,
    parse_file_paths_payload,
    save_uploaded_file,
    save_uploaded_files_parallel,
    validate_upload_file,
)
from recipes.models import Folder
from recipes.serializers import FolderSerializer, CreateFolderSerializer
from administration.permissions import ExecutionLimitPermission
from utils.common import generate_signed_url
import importlib
from django.contrib.auth.models import User, Group
from agents.models import UserMemory 
from django.db.models import Q
from hub.utils.token_cost_calculation import _get_model_costs
from utils.sse import sse_streaming_response

class CategoryAgentList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_groups = Group.objects.filter(user=request.user)
        allowed_category_ids = list(
            AllowedAgents.objects.filter(group__in=user_groups).values_list('category', flat=True)
        )
        if allowed_category_ids:
            categories = list(Category.objects.filter(id__in=allowed_category_ids))
        else:
            categories = list(Category.objects.all())

        # Bulk fetch all agents across all categories in one query
        all_agents = list(Agent.objects.filter(category__in=categories).select_related('category'))
        agents_by_category: dict = {}
        for _agent in all_agents:
            agents_by_category.setdefault(_agent.category_id, []).append(_agent)

        result = []
        for category in categories:
            agents = []
            # Add regular agents
            for agent in agents_by_category.get(category.id, []):
                system_prompt = ""
                try:
                    agent_module = importlib.import_module(
                        f'hub.core.prompt_hub.{agent.name}')
                    system_prompt = getattr(agent_module, "SYSTEM_PROMPT")
                except Exception as e:
                    pass

                agents.append(
                    {
                        'image_url': generate_signed_url("static", f'{agent.name}.png'),
                        'name': agent.name,
                        'description': agent.description,
                        'input_params': agent.input_params,
                        'output_params': agent.output_params,
                        'system_prompt': system_prompt if system_prompt else None
                    }
                )

            result.append({
                'label': category.name,
                'description': category.description,
                'agents': agents,
            })

        existing_categories = {entry['label']: entry for entry in result}

        for custom_agent in CustomAgent.objects.filter(status='approved', is_deleted=False):
            cat_label = custom_agent.category.strip() if custom_agent.category else ""
            if not cat_label:
                cat_label = "Custom Agents"
            agent_data = {
                'image_url': generate_signed_url("static", f'{custom_agent.name}.png'),
                'name': custom_agent.name,
                'description': custom_agent.description,
                'input_params': custom_agent.input_params,
                'output_params': custom_agent.output_params,
                'system_prompt': custom_agent.system_prompt,
                'is_custom': True,
                'agent_type': 'custom-agent'
            }
            if cat_label in existing_categories:
                existing_categories[cat_label]['agents'].append(agent_data)
            else:
                new_entry = {
                    'label': cat_label,
                    'description': "",
                    'agents': [agent_data],
                }
                result.append(new_entry)
                existing_categories[cat_label] = new_entry

        custom_supervisor_agents = []
        for custom_supervisor_agent in CustomSupervisorAgent.objects.filter(status='approved', is_deleted=False):
            custom_supervisor_agents.append(
                {
                    'image_url': generate_signed_url("static", f'{custom_supervisor_agent.name}.png'),
                    'name': custom_supervisor_agent.name,
                    'description': custom_supervisor_agent.description,
                    'supervisor_config': custom_supervisor_agent.supervisor_config,
                    'workers_config': custom_supervisor_agent.workers_config,
                    'max_iterations': custom_supervisor_agent.max_iterations,
                    'logging_config': custom_supervisor_agent.logging_config,
                    'is_custom': True,
                    'agent_type': 'custom-supervisor'
                }
            )
        result.append({
            'label': "Custom Supervisor Agents",
            'description': "",
            'agents': custom_supervisor_agents,
        })

        custom_sequential_agents = []
        for custom_sequential_agent in CustomSequentialAgent.objects.filter(status='approved', is_deleted=False):
            custom_sequential_agents.append(
                {
                    'image_url': generate_signed_url("static", f'{custom_sequential_agent.name}.png'),
                    'name': custom_sequential_agent.name,
                    'description': custom_sequential_agent.description,
                    'nodes_config': custom_sequential_agent.nodes_config,
                    'logging_config': custom_sequential_agent.logging_config,
                    'is_custom': True,
                    'agent_type': 'custom-sequential'
                }
            )
        result.append({
            'label': "Custom Sequential Agents",
            'description': "",
            'agents': custom_sequential_agents,
        })

        return Response(result, status=status.HTTP_200_OK)


def _resolve_try_me_file_paths(request):
    """
    Resolve file paths from pre-uploaded JSON or legacy multipart uploads.
    Returns (file_paths, error_response) where error_response is a DRF Response or None.
    """
    raw_paths = request.data.get("file_paths")
    if raw_paths:
        try:
            paths = assert_paths_owned_by_user(
                request.user.id, parse_file_paths_payload(raw_paths)
            )
            return paths, None
        except ValueError as exc:
            return [], Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    uploaded = request.FILES.getlist("file") if hasattr(request.FILES, "getlist") else []
    if not uploaded and "file" in request.FILES:
        uploaded = [request.FILES["file"]]

    if not uploaded:
        single = request.data.get("file_path")
        if single:
            try:
                paths = assert_paths_owned_by_user(
                    request.user.id, parse_file_paths_payload(single)
                )
                return paths, None
            except ValueError as exc:
                return [], Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return [], None

    try:
        paths = save_uploaded_files_parallel(request.user.id, uploaded)
        return paths, None
    except ValueError as exc:
        msg = str(exc)
        code = status.HTTP_413_REQUEST_ENTITY_TOO_LARGE if "maximum size" in msg.lower() else status.HTTP_400_BAD_REQUEST
        return [], Response({"error": msg}, status=code)


def _apply_try_me_files_to_request(request, metadata, user_input):
    file_paths, err = _resolve_try_me_file_paths(request)
    if err is not None:
        return None, err
    apply_file_paths_to_metadata(metadata, file_paths, user_id=request.user.id)
    if file_paths:
        metadata["file_names"] = file_names_from_paths(file_paths)
    user_input = augment_user_input_with_file_paths(user_input, file_paths)
    return user_input, None


class TryMeFileUploadView(APIView):
    """Upload a single file for Try Me chat (async parallel uploads from the client)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if "file" not in request.FILES:
            return Response(
                {"error": "Missing multipart field 'file'"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        uploaded = request.FILES["file"]
        try:
            validate_upload_file(uploaded)
            disk_path = save_uploaded_file(request.user.id, uploaded)
        except ValueError as exc:
            msg = str(exc)
            if "maximum size" in msg.lower():
                return Response({"error": msg}, status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
            return Response({"error": msg}, status=status.HTTP_400_BAD_REQUEST)

        size = uploaded.size
        if size is None:
            try:
                size = Path(disk_path).stat().st_size
            except OSError:
                size = 0

        return Response(
            {
                "path": disk_path,
                "name": uploaded.name,
                "size": size,
            },
            status=status.HTTP_201_CREATED,
        )


class ExecuteAgent(APIView):
    permission_classes = [IsAuthenticated, ExecutionLimitPermission]

    def post(self, request):
        _get_model_costs() # preload model costs to avoid DB hits during execution
        agent_name = request.data.get('name', None)
        # Multipart forms can sometimes include duplicate keys (e.g. an empty `user_input` followed by the real one).
        # Prefer the last non-empty value to avoid accidentally executing with "" and returning "None".
        user_input = request.data.get('user_input', None)
        if hasattr(request.data, "getlist"):
            user_inputs = request.data.getlist("user_input")
            if user_inputs:
                # Pick the last non-empty entry; fall back to the last entry if all are empty.
                last_non_empty = next((v for v in reversed(user_inputs) if str(v).strip()), None)
                user_input = last_non_empty if last_non_empty is not None else user_inputs[-1]

        if not str(user_input).strip():
            user_input = 'Provide a detailed summary'
        metadata = {
            "mode": "single",
            "user_id": request.user.id,
            "username": request.user.username
        }
        agent_type = request.data.get("agent_type", None)
        history = []

        if 'chat_history' in request.data:
            session_history = request.data.get('chat_history')
            session_history = json.loads(session_history)
            for message in session_history:
                if message['from'] == 'user':
                    history.append(HumanMessage(content=message['message']))
                elif message['from'] == 'ai':
                    history.append(AIMessage(content=message['message']))
        metadata['chat_history'] = history

        user_input, file_err = _apply_try_me_files_to_request(request, metadata, user_input)
        if file_err is not None:
            return file_err
        file_path = metadata.get("file_path")

        for key in request.POST:
            if key not in ['agent_name', 'user_input', 'file_path', 'file_paths', 'chat_history']:
                metadata[key] = request.POST.get(key)

        if agent_type == "custom-agent" or agent_type == "custom":
            agent_name = "SkeletonGraphAgent"
            input_params = json.loads(metadata["input_variables"])

            model = None
            index = None
            enrich_input_params_with_file_paths(
                input_params, metadata.get("file_paths") or [], request.user.id
            )
            mcp_file_path = metadata.get("file_path_mcp")
            for i, ip_obj in enumerate(input_params):
                if ip_obj["field_type"] == "file" and mcp_file_path:
                    ip_obj["input"] = mcp_file_path
                elif file_path and ip_obj["field_type"] == "file" and not ip_obj.get("input"):
                    ip_obj["input"] = file_path

                if ip_obj["name"] == "model":
                    # Always keep the model config object from input_params so the
                    # agent can use DB-configured defaults when caller doesn't pass one.
                    if ip_obj["name"] in metadata:
                        ip_obj["input"] = metadata[ip_obj["name"]]
                    model = ip_obj
                    index = i
                    continue

                if ip_obj["name"] in metadata:
                    ip_obj["input"] = metadata[ip_obj["name"]]

            if index is not None:
                del input_params[index]
            metadata["model"] = model
            metadata["input_variables"] = input_params
            metadata["rules"] = json.loads(metadata["rules"])
            metadata["outputType"] = json.loads(metadata["outputType"])
            metadata["agent_name"] = request.data.get('name', None)

            # Parse skills from request; fall back to DB lookup by agent name
            raw_skills = metadata.get("skills")
            if raw_skills:
                metadata["skills"] = json.loads(raw_skills) if isinstance(raw_skills, str) else raw_skills
            else:
                try:
                    saved_agent = CustomAgent.objects.filter(
                        name=metadata["agent_name"],
                        created_by=request.user,
                        is_deleted=False,
                    ).order_by("-created_on").first()
                    if saved_agent and saved_agent.skills:
                        metadata["skills"] = saved_agent.skills
                except Exception:
                    pass

        elif agent_type == "custom-supervisor":
            agent_name = "SupervisorGraphAgent"
            # Get supervisor agent configuration from request
            supervisor_config = json.loads(metadata.get("supervisor_config", "{}"))
            workers_config = json.loads(metadata.get("workers_config", "[]"))
            max_iterations = int(metadata.get("max_iterations", 10))
            logging_config = json.loads(metadata.get("logging_config", "{}"))
            
            # Parse input_variables if present
            input_variables = metadata.get("input_variables", [])
            if isinstance(input_variables, str):
                input_variables = json.loads(input_variables)
            
            # Build metadata for SupervisorGraphAgent (preserve chat_history and other fields)
            supervisor_metadata = {
                # hub.main expects a mode field; default to single to match other flows
                "mode": "single",
                "supervisor": supervisor_config,
                "workers": workers_config,
                "max_iterations": max_iterations,
                "logging_config": logging_config,
                "user_id": request.user,
                "username": request.user.username,
                "chat_history": metadata.get("chat_history", []),
                "input_variables": input_variables
            }
            metadata = supervisor_metadata

        elif agent_type == "custom-sequential":
            agent_name = "SequentialGraphAgent"
            # Get sequential agent configuration from request
            nodes_config = json.loads(metadata.get("nodes_config", "[]"))
            logging_config = json.loads(metadata.get("logging_config", "{}"))
            
            # Parse input_variables if present
            input_variables = metadata.get("input_variables", [])
            if isinstance(input_variables, str):
                input_variables = json.loads(input_variables)
            
            # Build metadata for SequentialGraphAgent
            sequential_metadata = {
                "mode": "single",
                "nodes": nodes_config,
                "logging_config": logging_config,
                "user_id": request.user,
                "username": request.user.username,
                "chat_history": metadata.get("chat_history", []),
                "input_variables": input_variables
            }
            metadata = sequential_metadata

        result = execute_agent(agent_name, user_input, metadata)
        user = request.user

        # Track token usage if metainfo is available
        if result.get('metainfo'):
            metainfo = result['metainfo']
            total_cost = metainfo.get('total_cost', 0)
            total_tokens = metainfo.get('total_tokens', 0)

            token_usage_kwargs = dict(
                user=user, cost=total_cost, token_count=total_tokens, status=True,
                source="agent",
            )

            if agent_type in ("custom-agent", "custom"):
                try:
                    custom_agent = CustomAgent.objects.get(
                        name=request.data.get('name'), created_by=user
                    )
                    token_usage_kwargs["custom_agent"] = custom_agent
                except CustomAgent.DoesNotExist:
                    pass
            elif agent_type == "custom-supervisor":
                try:
                    custom_supervisor = CustomSupervisorAgent.objects.get(
                        name=request.data.get('name'), created_by=user
                    )
                    token_usage_kwargs["custom_supervisor"] = custom_supervisor
                except CustomSupervisorAgent.DoesNotExist:
                    pass
            elif agent_type == "custom-sequential":
                try:
                    custom_sequential = CustomSequentialAgent.objects.get(
                        name=request.data.get('name'), created_by=user
                    )
                    token_usage_kwargs["custom_sequential"] = custom_sequential
                except CustomSequentialAgent.DoesNotExist:
                    pass
            else:
                try:
                    agent = Agent.objects.get(name=agent_name)
                    token_usage_kwargs["agent"] = agent
                except Agent.DoesNotExist:
                    pass

            TokenUsage.objects.create(**token_usage_kwargs)
            user_access = UserAccess.objects.get(user=user)
            user_access.tokens_used += total_tokens
            user_access.executions_used += 1
            user_access.save()
        
        return Response(result, status=status.HTTP_200_OK)


async def _track_tokens_async(metainfo: dict, user, agent_type: str, agent_display_name: str):
    """Write TokenUsage and update UserAccess quotas asynchronously."""
    total_cost = metainfo.get('total_cost', 0)
    total_tokens = metainfo.get('total_tokens', 0)

    token_usage_kwargs = dict(
        user=user, cost=total_cost, token_count=total_tokens, status=True, source="agent",
    )

    if agent_type in ("custom-agent", "custom"):
        try:
            custom_agent = await CustomAgent.objects.aget(name=agent_display_name, created_by=user)
            token_usage_kwargs["custom_agent"] = custom_agent
        except CustomAgent.DoesNotExist:
            pass
    elif agent_type == "custom-supervisor":
        try:
            custom_supervisor = await CustomSupervisorAgent.objects.aget(name=agent_display_name, created_by=user)
            token_usage_kwargs["custom_supervisor"] = custom_supervisor
        except CustomSupervisorAgent.DoesNotExist:
            pass
    elif agent_type == "custom-sequential":
        try:
            custom_sequential = await CustomSequentialAgent.objects.aget(name=agent_display_name, created_by=user)
            token_usage_kwargs["custom_sequential"] = custom_sequential
        except CustomSequentialAgent.DoesNotExist:
            pass

    await TokenUsage.objects.acreate(**token_usage_kwargs)
    try:
        user_access = await UserAccess.objects.aget(user=user)
        user_access.tokens_used += total_tokens
        user_access.executions_used += 1
        await user_access.asave()
    except UserAccess.DoesNotExist:
        pass


def _build_execute_agent_stream_context(request):
    """Sync request parsing for Try Me / agent SSE execute."""
    _get_model_costs()
    agent_name = request.data.get('name', None)
    user_input = request.data.get('user_input', None)
    if hasattr(request.data, "getlist"):
        user_inputs = request.data.getlist("user_input")
        if user_inputs:
            last_non_empty = next((v for v in reversed(user_inputs) if str(v).strip()), None)
            user_input = last_non_empty if last_non_empty is not None else user_inputs[-1]

    if not str(user_input).strip():
        user_input = 'Provide a detailed summary'
    metadata = {
        "mode": "single",
        "user_id": request.user.id,
        "username": request.user.username,
    }
    agent_type = request.data.get("agent_type", None)
    history = []

    if 'chat_history' in request.data:
        session_history = json.loads(request.data.get('chat_history'))
        for message in session_history:
            if message['from'] == 'user':
                history.append(HumanMessage(content=message['message']))
            elif message['from'] == 'ai':
                history.append(AIMessage(content=message['message']))
    metadata['chat_history'] = history

    user_input, file_err = _apply_try_me_files_to_request(request, metadata, user_input)
    if file_err is not None:
        return JsonResponse(file_err.data, status=file_err.status_code), None
    file_path = metadata.get("file_path")

    for key in request.POST:
        if key not in ['agent_name', 'user_input', 'file_path', 'file_paths', 'chat_history']:
            metadata[key] = request.POST.get(key)

    if agent_type in ("custom-agent", "custom"):
        agent_name = "SkeletonGraphAgent"
        input_params = json.loads(metadata["input_variables"])
        enrich_input_params_with_file_paths(
            input_params, metadata.get("file_paths") or [], request.user.id
        )
        mcp_file_path = metadata.get("file_path_mcp")
        model = None
        index = None
        for i, ip_obj in enumerate(input_params):
            if ip_obj["field_type"] == "file" and mcp_file_path:
                ip_obj["input"] = mcp_file_path
            elif file_path and ip_obj["field_type"] == "file" and not ip_obj.get("input"):
                ip_obj["input"] = file_path
            if ip_obj["name"] == "model":
                if ip_obj["name"] in metadata:
                    ip_obj["input"] = metadata[ip_obj["name"]]
                model = ip_obj
                index = i
                continue
            if ip_obj["name"] in metadata:
                ip_obj["input"] = metadata[ip_obj["name"]]
        if index is not None:
            del input_params[index]
        metadata["model"] = model
        metadata["input_variables"] = input_params
        metadata["rules"] = json.loads(metadata["rules"])
        metadata["outputType"] = json.loads(metadata["outputType"])
        metadata["agent_name"] = request.data.get('name', None)

        raw_skills = metadata.get("skills")
        if raw_skills:
            metadata["skills"] = json.loads(raw_skills) if isinstance(raw_skills, str) else raw_skills
        else:
            try:
                saved_agent = CustomAgent.objects.filter(
                    name=metadata["agent_name"],
                    created_by=request.user,
                    is_deleted=False,
                ).order_by("-created_on").first()
                if saved_agent and saved_agent.skills:
                    metadata["skills"] = saved_agent.skills
            except Exception:
                pass
    elif agent_type in ("custom-supervisor", "custom-sequential"):
        return JsonResponse(
            {"error": f"Streaming is not supported for agent_type={agent_type}"},
            status=400,
        ), None

    return None, {
        "agent_name": agent_name,
        "user_input": user_input,
        "metadata": metadata,
        "user": request.user,
        "agent_type": agent_type,
        "agent_display_name": request.data.get('name'),
    }


async def _execute_agent_event_stream(
    *,
    agent_name,
    user_input,
    metadata,
    user,
    agent_type,
    agent_display_name,
):
    done_data = None
    pending: list[str] = []
    MIN_BATCH_CHARS = 15

    def _flush_pending():
        if not pending:
            return None
        payload = f"data: {json.dumps({'type': 'chunk', 'content': ''.join(pending)})}\n\n"
        pending.clear()
        return payload

    yield ": stream-open\n\n"

    try:
        async for chunk in stream_agent(agent_name, user_input, metadata):
            if chunk.get("type") == "chunk":
                pending.append(chunk["content"])
                if sum(len(c) for c in pending) >= MIN_BATCH_CHARS:
                    flushed = _flush_pending()
                    if flushed:
                        yield flushed
            elif chunk.get("type") == "done":
                done_data = chunk
            else:
                flushed = _flush_pending()
                if flushed:
                    yield flushed
                yield f"data: {json.dumps(chunk)}\n\n"
    except Exception as e:
        flushed = _flush_pending()
        if flushed:
            yield flushed
        yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
        return

    flushed = _flush_pending()
    if flushed:
        yield flushed

    if done_data and done_data.get("metainfo"):
        try:
            await _track_tokens_async(done_data["metainfo"], user, agent_type, agent_display_name)
        except Exception:
            pass

    if done_data:
        yield f"data: {json.dumps(done_data)}\n\n"


class ExecuteAgentStream(APIView):
    permission_classes = [IsAuthenticated, ExecutionLimitPermission]

    def post(self, request):
        err, ctx = _build_execute_agent_stream_context(request)
        if err is not None:
            return err
        return sse_streaming_response(_execute_agent_event_stream(**ctx), request=request)


class TabDetails(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self,request):
        user = request.user
        agent_name = request.data.get('agent_name')
        if not user or not agent_name:
            return Response(
                {"error": "user and agent_name required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        tabs = (
            ChatHistory.objects
            .filter(user=user, agent_name=agent_name, is_deleted=False)
            .order_by("-created_at")
            .values("id", "tab_id", "tab_name")
        )
        

        memories_qs = (
            UserMemory.objects
            .filter(user=user)
            .filter(Q(agent_name=agent_name) | Q(agent_name__isnull=True))
            .values_list("memories", flat=True)
        )
        # Deduplicate and filter memory lines like chat_memory_service.py
        all_lines = []
        for mem in memories_qs:
            for line in str(mem).split("\n"):
                line = line.strip()
                if line:
                    all_lines.append(line)
        unique_lines = set(all_lines)
        filtered_lines = set(unique_lines)
        for line in unique_lines:
            for other in unique_lines:
                if line != other and line in other:
                    if len(line) < len(other):
                        filtered_lines.discard(line)
        merged_memories = "User memory: " + "\n".join(sorted(filtered_lines))
        

        return Response({"tabs": list(tabs) ,"memories": merged_memories}, status=status.HTTP_200_OK)
    

class TabHistory(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        id = request.data.get("id")

        if not id:
            return Response(
                {"error": "id required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        chat = get_object_or_404(
            ChatHistory,
            id=id,
            user=request.user,
            is_deleted=False
        )

        return Response(
            {
                "chat_history": chat.chat_history
            },
            status=status.HTTP_200_OK,
        )
        
        
    def delete(self, request):
        id = request.data.get("id")

        if not id:
            return Response(
                {"error": "id required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        chat = get_object_or_404(
            ChatHistory,
            id=id,
            user=request.user
        )

        chat.is_deleted = True
        chat.save(update_fields=["is_deleted"])

        return Response(
            {"message": "Tab History deleted successfully"},
            status=status.HTTP_204_NO_CONTENT,
        )
        
        
        
    


class FolderView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        folders = Folder.objects.filter(created_by=user).select_related("created_by")
        serializer = FolderSerializer(folders, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        user = request.user
        data = request.data
        data["created_by"] = user.id
        serializer = CreateFolderSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        id = request.data.get('id')
        folder = get_object_or_404(Folder, id=id)
        serializer = FolderSerializer(folder, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        id = request.data.get('id')
        folder = get_object_or_404(Folder, id=id)
        folder.delete()
        return Response({'message': 'Folder deleted successfully.'}, status=status.HTTP_204_NO_CONTENT)


class GenerateRecipeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user_input = request.data.get('user_input')
        if not user_input:
            return Response({'error': 'user_input is required'}, status=status.HTTP_400_BAD_REQUEST)

        agents = Agent.objects.all()
        tools = Tool.objects.all()

        agent_info = [{'name': agent.name, 'description': agent.description}
                      for agent in agents]
        tool_info = [{'name': tool.name, 'description': tool.description}
                     for tool in tools]

        result = generate_recipe(user_input, agent_info, tool_info)

        return Response(result, status=status.HTTP_200_OK)


class CustomAgentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        user = request.user
        if pk:
            custom_agent = get_object_or_404(CustomAgent, pk=pk)
            serializer = CustomAgentSerializer(custom_agent)
            return Response(serializer.data, status=status.HTTP_200_OK)
        else:
            status_filter = request.query_params.get('status', None)
            filters = {
                'created_by': user,
                'is_deleted': False
            }
            if status_filter:
                # Handle comma-separated status values
                status_values = status_filter.split(',')
                if len(status_values) > 1:
                    filters['status__in'] = status_values
                else:
                    filters['status'] = status_filter

            custom_agents = CustomAgent.objects.filter(**filters)
            serializer = CustomAgentSerializer(custom_agents, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        user = request.user
        data = request.data.copy()
        data['created_by'] = user.id
        agent_name = data.get('name', '').strip()
        if agent_name and CustomAgent.objects.filter(name=agent_name, created_by=user, is_deleted=False).exists():
            return Response(
                {"name": [f"A custom agent with the name '{agent_name}' already exists."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = CustomAgentSerializer(data=data)
        if serializer.is_valid():
            serializer.save(created_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, pk):
        custom_agent = get_object_or_404(CustomAgent, pk=pk)

        # Get the original status to check if it's being updated
        original_status = custom_agent.status

        serializer = CustomAgentSerializer(
            custom_agent, data=request.data, partial=True)
        if serializer.is_valid():
            updated_agent = serializer.save()

            # If status was updated, create a record in StatusManagement
            if 'status' in request.data and original_status != updated_agent.status:
                StatusManagement.objects.create(
                    agent=custom_agent,
                    status_from=original_status,
                    status_to=updated_agent.status,
                    status_changed_by=request.user,
                    comments=f"Status updated from {original_status} to {updated_agent.status} via API"
                )

            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        custom_agent = get_object_or_404(CustomAgent, pk=pk)
        custom_agent.is_deleted = True
        custom_agent.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomAgentImageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user

        mimetype = request.data.get("mimetype")
        agent_id = request.data.get("agent_id")

        if not mimetype or not agent_id:
            return Response(
                {"error": "mimetype and agent_id required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if mimetype not in ALLOWED_MIME_TYPES:
            return Response(
                {"error": "Unsupported file type"},
                status=status.HTTP_400_BAD_REQUEST
            )

        extension = ALLOWED_MIME_TYPES[mimetype]

        agent = get_object_or_404(CustomAgent, id=agent_id, created_by=user)

        agent_name = agent.name.replace(" ", "_")

        blob_name = f"{user.id}_{agent_name}.{extension}"

        upload_url = generate_signed_url("static", blob_name, 10, True)

        # store blob path
        agent.blob_name = blob_name
        agent.save(update_fields=["blob_name"])

        return Response({
            "upload_url": upload_url,
        })

class CustomSupervisorAgentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        user = request.user
        if pk:
            custom_supervisor_agent = get_object_or_404(CustomSupervisorAgent, pk=pk)
            serializer = CustomSupervisorAgentSerializer(custom_supervisor_agent)
            return Response(serializer.data, status=status.HTTP_200_OK)
        else:
            status_filter = request.query_params.get('status', None)
            filters = {
                'created_by': user,
                'is_deleted': False
            }
            if status_filter:
                # Handle comma-separated status values
                status_values = status_filter.split(',')
                if len(status_values) > 1:
                    filters['status__in'] = status_values
                else:
                    filters['status'] = status_filter

            custom_supervisor_agents = CustomSupervisorAgent.objects.filter(**filters)
            serializer = CustomSupervisorAgentSerializer(custom_supervisor_agents, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        user = request.user
        data = request.data.copy()
        data['created_by'] = user.id
        agent_name = data.get('name', '').strip()
        if agent_name and CustomSupervisorAgent.objects.filter(name=agent_name, created_by=user, is_deleted=False).exists():
            return Response(
                {"name": [f"A custom supervisor agent with the name '{agent_name}' already exists."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = CustomSupervisorAgentSerializer(data=data)
        if serializer.is_valid():
            serializer.save(created_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, pk):
        custom_supervisor_agent = get_object_or_404(CustomSupervisorAgent, pk=pk)

        # Get the original status to check if it's being updated
        original_status = custom_supervisor_agent.status

        serializer = CustomSupervisorAgentSerializer(
            custom_supervisor_agent, data=request.data, partial=True)
        if serializer.is_valid():
            updated_agent = serializer.save()

            # If status was updated, create a record in StatusManagement
            if 'status' in request.data and original_status != updated_agent.status:
                StatusManagement.objects.create(
                    agent=None,  # StatusManagement doesn't support CustomSupervisorAgent yet
                    status_from=original_status,
                    status_to=updated_agent.status,
                    status_changed_by=request.user,
                    comments=f"Status updated from {original_status} to {updated_agent.status} via API"
                )

            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        custom_supervisor_agent = get_object_or_404(CustomSupervisorAgent, pk=pk)
        custom_supervisor_agent.is_deleted = True
        custom_supervisor_agent.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CustomSequentialAgentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        user = request.user
        if pk:
            custom_sequential_agent = get_object_or_404(CustomSequentialAgent, pk=pk)
            serializer = CustomSequentialAgentSerializer(custom_sequential_agent)
            return Response(serializer.data, status=status.HTTP_200_OK)
        else:
            status_filter = request.query_params.get('status', None)
            filters = {
                'created_by': user,
                'is_deleted': False
            }
            if status_filter:
                # Handle comma-separated status values
                status_values = status_filter.split(',')
                if len(status_values) > 1:
                    filters['status__in'] = status_values
                else:
                    filters['status'] = status_filter

            custom_sequential_agents = CustomSequentialAgent.objects.filter(**filters)
            serializer = CustomSequentialAgentSerializer(custom_sequential_agents, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        user = request.user
        data = request.data.copy()
        data['created_by'] = user.id
        agent_name = data.get('name', '').strip()
        if agent_name and CustomSequentialAgent.objects.filter(name=agent_name, created_by=user, is_deleted=False).exists():
            return Response(
                {"name": [f"A custom sequential agent with the name '{agent_name}' already exists."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = CustomSequentialAgentSerializer(data=data)
        if serializer.is_valid():
            serializer.save(created_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, pk):
        custom_sequential_agent = get_object_or_404(CustomSequentialAgent, pk=pk)

        # Get the original status to check if it's being updated
        original_status = custom_sequential_agent.status

        serializer = CustomSequentialAgentSerializer(
            custom_sequential_agent, data=request.data, partial=True)
        if serializer.is_valid():
            updated_agent = serializer.save()

            # If status was updated, create a record in StatusManagement
            if 'status' in request.data and original_status != updated_agent.status:
                StatusManagement.objects.create(
                    agent=None,  # StatusManagement doesn't support CustomSequentialAgent yet
                    status_from=original_status,
                    status_to=updated_agent.status,
                    status_changed_by=request.user,
                    comments=f"Status updated from {original_status} to {updated_agent.status} via API"
                )

            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        custom_sequential_agent = get_object_or_404(CustomSequentialAgent, pk=pk)
        custom_sequential_agent.is_deleted = True
        custom_sequential_agent.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class SmartRecruitAPI(APIView):
    permission_classes = [IsAuthenticated]

    username = os.environ.get("DB_USER")
    password = os.environ.get("DB_PASSWORD")
    host = os.environ.get("DB_HOST")
    database = os.environ.get("DB_STAGING_NAME")
    port = os.environ.get("DB_PORT")

    if not all([username, password, host, database, port]):
        raise ValueError(
            "PostgreSQL connection requires 'user', 'password', 'host', 'port', and 'database' in the config.")

    connection_string = f"postgresql+psycopg2://{username}:{password}@{host}:{port}/{database}"

    def get(self, request):
        engine = create_engine(self.connection_string)
        with engine.connect() as connection:
            query = text(
                f"""
                    SELECT job_title, department, description, experience, must_have_skills, good_to_have_skills, location, specific_tool_knowledge
                    FROM hr_jd
                """)

            result = connection.execute(query)
            rows = result.fetchall()

        jd_list = [
            {
                "job_title": row[0],
                "years_of_experience": row[3],
                "must_have_skills": row[4],
                "good_to_have_skills": row[5],
                "specific_tool_knowledge": row[7],
            }
            for row in rows
        ]
        return Response(jd_list, status=status.HTTP_200_OK)


class AgentCommentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, agent_id=None):
        """
        Get all comments for a specific agent.
        """
        if not agent_id:
            return Response({"error": "Agent ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if agent exists
        agent = get_object_or_404(CustomAgent, pk=agent_id)

        # Get all management records (comments) for this agent
        comments = StatusManagement.objects.filter(
            agent=agent
        ).select_related('agent', 'tool', 'status_changed_by').order_by('-status_changed_on')
        serializer = StatusManagementSerializer(comments, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request, agent_id=None):
        """
        Create a new comment for a specific agent.
        """
        if not agent_id:
            return Response({"error": "Agent ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Check if agent exists
        if request.data.get('status_type') == 'tool':
            element = get_object_or_404(Tool, pk=agent_id)
        else:
            element = get_object_or_404(CustomAgent, pk=agent_id)
        # Prepare data for serializer
        data = request.data.copy()
        data['agent'] = element.id
        data['status_changed_by'] = request.user.id

        # Default to current status if not provided
        if 'status_from' not in data:
            data['status_from'] = element.status

        # If status_to is provided and different from current status, update agent status
        if 'status_to' in data and data['status_to'] != element.status:
            element.status = data['status_to']
            element.save()

        serializer = StatusManagementSerializer(data=data)
        if serializer.is_valid():
            serializer.save(status_changed_by=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TraceListView(APIView):
    """Return traces for the authenticated user using Langfuse API.

    Results are paginated with 20 items per page. Clients can control pagination
    with a `page_number` query parameter. Optionally a `name` parameter may be
    supplied to filter traces belonging to a particular agent or trace name.

    The Langfuse SDK returns each trace as a list of key/value pairs; this
    view converts those lists into standard dictionaries before returning the
    response.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_id = request.user.username
        limit = 20
        # allow clients to specify which page to fetch and optionally filter by
        # agent/trace name
        try:
            page = int(request.query_params.get("page_number", 1))
        except ValueError:
            page = 1

        agent_name = request.query_params.get("name", None)
        if agent_name:
            traces = langfuse.api.trace.list(
                limit=limit, page=page, user_id=user_id, name=agent_name
            )
        else:
            traces = langfuse.api.trace.list(limit=limit, page=page, user_id=user_id)

        formatted_traces = []
        for trace in traces.data:
            formatted_trace = {}
            for item in trace:
                formatted_trace[item[0]] = item[1]
            formatted_traces.append(formatted_trace)

        return Response(
            {"page": page, "limit": limit, "data": formatted_traces},
            status=status.HTTP_200_OK,
        )


class TraceDetailView(APIView):
    """Retrieve a single trace by its ID.

    The `trace_id` path parameter is passed directly to
    `langfuse.api.trace.get`. The returned object is normalized from a list of
    key/value pairs into a dictionary.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, trace_id):
        try:
            trace = langfuse.api.trace.get(trace_id)
        
            formatted_trace = {}
            for item in trace:
                formatted_trace[item[0]] = item[1]
            
            if formatted_trace.get("user_id")!= request.user.username:
                return Response({"error": "You do not have permission to access this trace."}, status=status.HTTP_403_FORBIDDEN)
            
            return Response(formatted_trace, status=status.HTTP_200_OK)
        
        except Exception as e:
            return Response({"error": "Trace not found."}, status=status.HTTP_404_NOT_FOUND)

class StaffCustomAgentView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        # Check if user is staff
        if not user.is_staff:
            return Response(
                {"error": "You must be a staff member to access this API"},
                status=status.HTTP_403_FORBIDDEN
            )

        # Get the user's single group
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
            'is_deleted': False
        }

        # Handle status filter
        status_filter = request.query_params.get('status', None)
        
        if status_filter:
            # Handle comma-separated status values
            status_values = status_filter.split(',')
            # status_values = [s.strip() for s in status_filter.split(',')]
            if len(status_values) > 1:
                filters['status__in'] = status_values
            else:
                filters['status'] = status_filter
            
            
        # Get custom agents
        custom_agents = CustomAgent.objects.filter(**filters)
        serializer = CustomAgentSerializer(custom_agents, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK)


class ExportAgentToAzureView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, agent_id):

        # 1. Fetch agent owned by requesting user
        try:
            agent = CustomAgent.objects.get(id=agent_id, created_by=request.user)  # adjust ownership field
        except CustomAgent.DoesNotExist:
            return Response(
                {"error": "Agent not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        # 2. Validate credentials payload
        serializer = AzureExportSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        # 3. Export (with model check inside)
        try:
            result = export_agent(agent, serializer.validated_data)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_502_BAD_GATEWAY)

        # 4. Build response — use 201 if clean, 207 if exported with a warning
        has_warning = result.get("warning") is not None
        response_status = status.HTTP_207_MULTI_STATUS if has_warning else status.HTTP_201_CREATED

        return Response(
            {
                "message": "Agent exported to Azure AI Foundry."
                if not has_warning
                else "Agent exported to Azure AI Foundry with warnings.",
                "azure_agent_id": result["azure_agent_id"],
                "model": result["model"],
                "warning": result["warning"],  # None if all good
            },
            status=response_status,
        )