import logging
import uuid
from django.shortcuts import get_object_or_404, render
from django.views import View
from django.conf import settings
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
import json
import os
from config.settings import TIME_ZONE, CURRENT_DB
from .models import ExecutionHistory, Folder, Recipe, ExecutionInterrupt
from .serializers import (
    CreateRecipeSerializer,
    ExecutionSerializer,
    LIST_PREVIEW_NODE_LIMIT,
    RecipeListSerializer,
    RecipeSerializer,
)
from .services import WorkflowEngine, condition_propogation
from .sequential_service import sequential_engine
from administration.permissions import ExecutionLimitPermission
from utils.common import generate_signed_url
from user_files.tool_enrichment import (
    apply_vault_tool_enrichment_to_workflow,
    build_vault_dropdown_values,
    workflow_contains_vault_tool,
)
from .prefect_service import Engine
from .orchestration_uploads import process_orchestration_file_placements
from .workflow_overrides import (
    WorkflowOverridesValidationError,
    apply_workflow_input_overrides,
    build_orchestration_schema_from_workflow,
)
import time
import asyncio
from prefect import get_client
from prefect.client.schemas.filters import DeploymentFilter, DeploymentFilterName
from utils.common import TTLCache
from hub.utils.async_utils import run_async_in_new_thread
from hub.utils.path_utils import resolve_data_path
from hub.utils.token_cost_calculation import _get_model_costs
from hub.core.toolkit.tools.UploadToAzureBlobTool import UploadToAzureBlobTool
import re
import sqlite3
import requests as http_requests
from pathlib import Path
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.test import APIRequestFactory,force_authenticate
from agents.views import ExecuteAgent
from agents.models import CustomAgent, CustomSupervisorAgent, CustomSequentialAgent
from langfuse import propagate_attributes
from langfuse_client import langfuse

request_logger = logging.getLogger('requests')

# Short-lived per-user caches to avoid redundant network calls on every page load.
# Key: str(user_id), Value: deployments dict / vault list
_deployments_cache = TTLCache(ttl_seconds=60)       # Prefect schedules rarely change
_vault_cache = TTLCache(ttl_seconds=300)             # Azure file list, 5-min TTL


def _deployments_cache_key(user_id, environment: str | None, recipe_id, folder_name) -> str | None:
    """Cache only the common list view; filtered requests always hit Prefect fresh."""
    if recipe_id or folder_name:
        return None
    return f"{user_id}:{environment or 'all'}"


def _invalidate_user_deployments_cache(user_id) -> None:
    _deployments_cache.invalidate_prefix(f"{user_id}:")


# Helper Function to parse the RRULE string
def parse_rrule_to_components(rrule_str):
    """Parse an RRULE string and extract day of week, hour, minute, and second"""
    # Initialize default values
    components = {
        "day_of_week": None,
        "hour": 0,
        "minute": 0,
        "second": 0
    }

    # Extract BYDAY (day of week) — capture full comma-separated list e.g. "MO,WE,FR"
    byday_match = re.search(r'BYDAY=((?:[A-Z]{2},?)+)', rrule_str)
    if byday_match:
        code_to_abbrev = {
            "MO": "mon", "TU": "tue", "WE": "wed", "TH": "thu",
            "FR": "fri", "SA": "sat", "SU": "sun",
        }
        day_codes = [d.strip() for d in byday_match.group(1).split(',') if d.strip()]
        abbrevs = [code_to_abbrev[d] for d in day_codes if d in code_to_abbrev]
        if abbrevs:
            components["day_of_week"] = ','.join(abbrevs)

    # Extract BYHOUR
    byhour_match = re.search(r'BYHOUR=(\d+)', rrule_str)
    if byhour_match:
        components["hour"] = int(byhour_match.group(1))

    # Extract BYMINUTE
    byminute_match = re.search(r'BYMINUTE=(\d+)', rrule_str)
    if byminute_match:
        components["minute"] = int(byminute_match.group(1))

    # Extract BYSECOND
    bysecond_match = re.search(r'BYSECOND=(\d+)', rrule_str)
    if bysecond_match:
        components["second"] = int(bysecond_match.group(1))
    else:
        # If BYSECOND is not specified, default to 0
        components["second"] = 0

    return components


class RecipeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Start timing the API call
        start_time = time.time()
        
        # Log API call with request details
        request_logger.info(
            f"API CALL: GET /api/recipes/ - User: {request.user.username} (ID: {request.user.id}) - "
            f"Query Params: {dict(request.query_params)}"
        )
        
        user = request.user
        environment = request.query_params.get('environment')
        folder_name = request.query_params.get('folder')
        solution = request.query_params.get('solution')
        recipe_id = request.query_params.get('id')

        recipes = (
            Recipe.objects.filter(author=user, is_deleted=False)
            .select_related("author", "folder", "folder__created_by")
        )
        if recipe_id:
            recipes = recipes.filter(id=recipe_id)
        if environment:
            recipes = recipes.filter(environment=environment)
        if folder_name:
            folder = get_object_or_404(Folder, name=folder_name)
            recipes = recipes.filter(folder=folder)
        if solution:
            recipes = recipes.filter(is_solution=True)
        recipes = recipes.order_by('-created_on')
        list_view = not recipe_id
        if list_view:
            serialized_recipes = RecipeListSerializer(recipes, many=True).data
        else:
            serialized_recipes = RecipeSerializer(recipes, many=True).data

        # Vault dropdown: cache per user for 5 minutes (Azure listing is slow)
        vault_dropdown_values = None
        if any(
            workflow_contains_vault_tool(r.get("workflow") or {})
            for r in serialized_recipes
        ):
            vault_cache_key = str(user.id)
            vault_dropdown_values = _vault_cache.get(vault_cache_key)
            if vault_dropdown_values is None:
                vault_dropdown_values = build_vault_dropdown_values(user.id)
                _vault_cache.set(vault_cache_key, vault_dropdown_values)

        # Only fetch Prefect schedules for active recipes (not inactive)
        should_fetch_schedules = environment != 'inactive'

        # Batch fetch all deployments in one Prefect API call; cache list views for 60s
        deployments_map: dict = {}
        if should_fetch_schedules and serialized_recipes:
            dep_cache_key = _deployments_cache_key(
                user.id, environment, recipe_id, folder_name
            )
            if dep_cache_key:
                deployments_map = _deployments_cache.get(dep_cache_key) or {}

            if not deployments_map:
                recipe_names = [r['name'] for r in serialized_recipes]

                async def fetch_all_deployments():
                    async with get_client() as client:
                        deployment_filter = DeploymentFilter(
                            name=DeploymentFilterName(any_=recipe_names)
                        )
                        deployments = await asyncio.wait_for(
                            client.read_deployments(deployment_filter=deployment_filter),
                            timeout=3.0,
                        )
                        return {d.name: d for d in deployments}

                try:
                    deployments_map = run_async_in_new_thread(fetch_all_deployments)
                    if dep_cache_key and deployments_map:
                        _deployments_cache.set(dep_cache_key, deployments_map)
                    request_logger.info(
                        f"Fetched {len(deployments_map)} Prefect deployments "
                        f"for {len(serialized_recipes)} recipes"
                    )
                except Exception as e:
                    request_logger.warning(f"Error fetching Prefect deployments: {str(e)}")
                    deployments_map = {}

        image_url_cache: dict[str, str] = {}
        for recipe in serialized_recipes:
            wf = recipe.get("workflow") or {}
            nodes = wf.get("nodes") or []
            if list_view:
                nodes = nodes[:LIST_PREVIEW_NODE_LIMIT]
            for step in nodes:
                data = step.get("data")
                if not isinstance(data, dict):
                    continue
                blob_key = f'{data["name"]}.png'
                if blob_key not in image_url_cache:
                    image_url_cache[blob_key] = generate_signed_url(
                        "static", blob_key)
                data["image_url"] = image_url_cache[blob_key]
            apply_vault_tool_enrichment_to_workflow(
                wf, user.id, vault_dropdown_values=vault_dropdown_values
            )

            # Look up deployment from the batch-fetched map
            if should_fetch_schedules:
                deployment = deployments_map.get(recipe['name'])
            else:
                # For inactive recipes, skip Prefect lookup and set schedule to None
                deployment = None

            if deployment and hasattr(deployment, 'schedules') and deployment.schedules:
                schedules_list = []
                for sched in deployment.schedules:
                    if hasattr(sched.schedule, 'rrule'):
                        components = parse_rrule_to_components(sched.schedule.rrule)
                        schedules_list.append({
                            "schedule_id": str(sched.id),
                            "day_of_week": components['day_of_week'],
                            "hour": components['hour'],
                            "minute": components['minute'],
                            "second": components['second'],
                        })
                recipe["schedules"] = schedules_list
            else:
                recipe["schedules"] = []
            # Backward-compat alias so existing code reading recipe.schedule still works
            recipe["schedule"] = recipe["schedules"][0] if recipe["schedules"] else None
        
        # Calculate execution time
        execution_time = time.time() - start_time
        
        request_logger.info(
            f"API RESPONSE: GET /api/recipes/ - User: {request.user.username} - "
            f"Returned {len(serialized_recipes)} recipe(s) - "
            f"Execution Time: {execution_time:.3f}s - Status: {status.HTTP_200_OK}"
        )
        return Response(serialized_recipes, status=status.HTTP_200_OK)

    def post(self, request):
        request_logger.info(
            f"Request method: {request.method}, Path: {request.path}, User: {request.user}, Params: {request.query_params}")
        user = request.user
        data = request.data.copy()
        data['author'] = user.id
        folder_name = data.get('folder', None)
        if folder_name:
            folder = get_object_or_404(Folder, name=folder_name)
            data['folder'] = folder.id
        else:
            data['folder'] = None

        recipe_id = data.get('id', None)
        workflow = data.get('workflow', None)
        workflow = condition_propogation(workflow)
        # TODO move update feature to PUT method
        old_name = None
        if recipe_id:
            recipe_instance = get_object_or_404(
                Recipe, id=recipe_id, author=user)
            old_name = recipe_instance.name
            serializer = CreateRecipeSerializer(
                recipe_instance, data=data, partial=True)
        else:
            serializer = CreateRecipeSerializer(data=data)

        if serializer.is_valid():
            serializer.save(author=user)
            response_body = serializer.data
            apply_vault_tool_enrichment_to_workflow(
                (response_body.get("workflow") or {}), user.id
            )
            if recipe_id:
                new_name = serializer.instance.name
                new_workflow = serializer.instance.workflow

                async def sync_to_prefect():
                    try:
                        async with get_client() as client:
                            deployment_filter = DeploymentFilter(name={"any_": [old_name]})
                            deployments = await client.read_deployments(
                                deployment_filter=deployment_filter, limit=1
                            )
                            if not deployments:
                                return
                            deployment = deployments[0]
                            existing_params = dict(deployment.parameters or {})
                            existing_params["data"] = new_workflow
                            patch_body = {"parameters": existing_params}
                            if new_name != old_name:
                                patch_body["name"] = new_name
                            await client.request(
                                "PATCH",
                                "/deployments/{id}",
                                path_params={"id": str(deployment.id)},
                                json=patch_body,
                            )
                    except Exception as e:
                        request_logger.warning(
                            f"Failed to sync recipe {recipe_id} changes to Prefect: {e}"
                        )

                try:
                    asyncio.run(sync_to_prefect())
                except Exception as e:
                    request_logger.warning(f"Prefect sync failed for recipe {recipe_id}: {e}")

                return Response(response_body, status=status.HTTP_200_OK)
            else:
                return Response(response_body, status=status.HTTP_201_CREATED)
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        try:
            data = request.data.copy()
            id = data.get('id', None)
            recipe = Recipe.objects.get(id=id)
            recipe.is_deleted = True
            recipe.save()

            return Response({'message': 'Recipe soft deleted successfully.'}, status=status.HTTP_204_NO_CONTENT)
        except Recipe.DoesNotExist:
            return Response({'message': 'Recipe not found.'}, status=status.HTTP_404_NOT_FOUND)

    def put(self, request):
        recipe_id = request.data.get('id')
        recipe = get_object_or_404(Recipe, id=recipe_id)
        new_environment = request.data.get('move_to', None)
        new_folder = request.data.get('move_folder', None)
        if new_environment:
            if new_environment not in ['active', 'inactive']:

                return Response({'message': 'Invalid environment'}, status=status.HTTP_400_BAD_REQUEST)
        if new_folder:
            new_folder = get_object_or_404(Folder, name=new_folder)
        if new_environment:
            if new_environment == "inactive":
                pass
            recipe.environment = new_environment
        if new_folder:
            recipe.folder = new_folder
        recipe.save()
        if new_environment:
            _invalidate_user_deployments_cache(request.user.id)

        return Response({'message': 'Recipe updated successfully'}, status=status.HTTP_200_OK)


class RecipeHistoryList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, recipe_id):
        try:
            recipe = Recipe.objects.get(id=recipe_id)
        except Recipe.DoesNotExist:
            return Response(
                {"detail": "Recipe not found."}, status=status.HTTP_404_NOT_FOUND
            )

        # TODO add pagination

        executions = ExecutionHistory.objects.filter(recipe=recipe) \
            .order_by('-executed_at')[:10] \
            .values('id', 'recipe', 'recipe_data', 'status', 'stepwise_status',
                    'error', 'traceback', 'executed_at', 'completed_at')

        for recipe in executions:
            for step in recipe["recipe_data"]["nodes"]:
                step = step["data"]
                step["image_url"] = generate_signed_url(
                    "static", f'{step["name"]}.png')

        return Response(executions, status=status.HTTP_200_OK)


class RecipeScheduler(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        session_id = str(uuid.uuid4())

        recipe_id = request.data.get("id")
        trigger = request.data.get("trigger")

        errors = {}
        if not recipe_id:
            errors["id"] = "Recipe id is required."
        if not isinstance(trigger, dict):
            errors["trigger"] = "trigger is required."

        if errors:
            return Response(
                {"message": "Invalid schedule request.", "errors": errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        hour = trigger.get("hour")
        minute = trigger.get("minute")
        if hour is None or minute is None:
            errors["time"] = "hour and minute are required."
        else:
            try:
                hour = int(hour)
                minute = int(minute)
            except (TypeError, ValueError):
                errors["time"] = "hour and minute must be integers."
            else:
                if not (0 <= hour <= 23 and 0 <= minute <= 59):
                    errors["time"] = "Invalid time; hour must be 0-23 and minute 0-59."

        day_map = {
            'mon': 'MO', 'tue': 'TU', 'wed': 'WE', 'thu': 'TH',
            'fri': 'FR', 'sat': 'SA', 'sun': 'SU'
        }
        day_of_week = (trigger.get('day_of_week') or '').strip()
        if not day_of_week:
            errors["day_of_week"] = "At least one day of week is required."

        byday_values = []
        if day_of_week and not errors:
            days = day_of_week.lower().split(',')
            invalid_days = [
                d.strip() for d in days
                if d.strip() and day_map.get(d.strip()) is None
            ]
            if invalid_days:
                errors["day_of_week"] = (
                    f"Invalid day(s): {', '.join(invalid_days)}. "
                    "Use mon,tue,wed,thu,fri,sat,sun."
                )
            else:
                byday_values = [
                    day_map[day.strip()] for day in days if day.strip()
                ]

        if errors:
            return Response(
                {"message": "Invalid schedule request.", "errors": errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        byday_values = sorted(set(byday_values))
        byday_str = ','.join(byday_values)
        rrule = f"FREQ=WEEKLY;BYDAY={byday_str};BYHOUR={hour};BYMINUTE={minute}"

        recipe = get_object_or_404(Recipe, id=recipe_id, author=user, is_deleted=False)
        _id = str(recipe_id)

        deployment_filter = DeploymentFilter(name=DeploymentFilterName(any_=[recipe.name]))

        async def append_schedule_to_existing():
            from prefect.client.schemas.schedules import RRuleSchedule
            async with get_client() as client:
                deployments = await client.read_deployments(
                    deployment_filter=deployment_filter, limit=1
                )
                if not deployments:
                    return False
                rr_schedule = RRuleSchedule(rrule=rrule, timezone='Asia/Kolkata')
                await client.create_deployment_schedules(
                    deployments[0].id,
                    [(rr_schedule, True)],
                )
                return True

        try:
            deployment_exists = run_async_in_new_thread(append_schedule_to_existing)
        except Exception:
            # Prefect unreachable or no deployment found — fall through to Engine()
            deployment_exists = False

        _invalidate_user_deployments_cache(user.id)

        if not deployment_exists:
            # No deployment yet (or couldn't reach Prefect) — create via Engine as before
            Engine(
                data=recipe.workflow, recipe=recipe, user=user,
                schedule=True, trigger=rrule,
                db_used=CURRENT_DB, session_id=session_id,
            )

        return Response(
            {"message": f"Schedule added to job '{_id}' successfully"},
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request):
        user = request.user
        recipe_id = str(request.data.get("id"))
        schedule_id = request.data.get("schedule_id")  # optional Prefect schedule UUID
        try:
            recipe = get_object_or_404(Recipe, id=recipe_id, author=user, is_deleted=False)
            deployment_filter = DeploymentFilter(
                name=DeploymentFilterName(any_=[recipe.name])
            )

            async def remove():
                async with get_client() as client:
                    deployments = await client.read_deployments(
                        deployment_filter=deployment_filter, limit=1
                    )
                    if not deployments:
                        return False
                    dep_id = deployments[0].id
                    if schedule_id:
                        # Remove only the targeted schedule
                        await client.delete_deployment_schedule(
                            deployment_id=dep_id,
                            schedule_id=uuid.UUID(schedule_id),
                        )
                    else:
                        # Legacy: remove the entire deployment (all schedules)
                        await client.delete_deployment(deployment_id=dep_id)
                    return True

            success = run_async_in_new_thread(remove)
            if success:
                _invalidate_user_deployments_cache(request.user.id)
                return Response(
                    {"message": f"Schedule removed from job '{recipe_id}' successfully"},
                    status=status.HTTP_200_OK,
                )
            return Response(
                {"message": f"Deployment for '{recipe.name}' not found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        except Exception as e:
            import traceback
            print(traceback.format_exc())
            return Response({"message": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ExecuteWorkflow(APIView):
    permission_classes = [IsAuthenticated, ExecutionLimitPermission]

    def post(self, request):
        _get_model_costs() # preload model costs to avoid DB hits during execution

        user = request.user
        payload = request.data
        if not isinstance(payload, dict):
            return Response(
                {"error": "Request payload must be a JSON object"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        workflow = payload.get("workflow") if isinstance(payload.get("workflow"), dict) else payload
        raw_session = payload.get("session_id")
        if isinstance(raw_session, str) and raw_session.strip():
            session_id = raw_session.strip()
        else:
            session_id = str(uuid.uuid4())

        node_overrides = payload.get("node_overrides")
        if node_overrides is not None:
            try:
                workflow = apply_workflow_input_overrides(workflow, node_overrides)
            except WorkflowOverridesValidationError as e:
                return Response(
                    {"error": str(e)},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        
        # Extract workflow metadata
        workflow_nodes_count = len(workflow.get("nodes", [])) if isinstance(workflow, dict) else 0
        workflow_name = "Untitled Workflow"
        workflow_id = None
        
        # Attempt to extract workflow name from first node or request context
        if isinstance(workflow, dict) and workflow.get("nodes"):
            first_node = workflow["nodes"][0].get("data", {})
            workflow_name = first_node.get("name", "Untitled Workflow")
        
        with langfuse.start_as_current_observation(
            as_type="span",
            name=f"Workflow: {workflow_name}"
        ) as span:
            # print("Username: ", user.username)
            with propagate_attributes(
                session_id=session_id,
                user_id=user.username,
                metadata={
                    "endpoint": "execute-workflow",
                    "username": user.username,
                    "workflow_name": workflow_name,
                    "workflow_id": workflow_id,
                    "workflow_nodes_count": workflow_nodes_count,
                    "user_full_name": f"{user.first_name} {user.last_name}".strip() or user.username,
                    "execution_type": "ad-hoc"
                }
            ):
                try:
                    # Prepare detailed input information
                    input_info = {
                        "workflow_name": workflow_name,
                        "nodes_count": workflow_nodes_count,
                        "node_names": [node.get("data", {}).get("name", "Unknown") for node in workflow.get("nodes", [])] if isinstance(workflow, dict) else []
                    }
                    
                    result = WorkflowEngine().execute_workflow(
                        workflow, 
                        recipe=None, 
                        user=user,
                        session_id=session_id
                    )
                    
                    # Update span with execution details
                    span.update(
                        input=input_info,
                        output={
                            "success": result.get("success", False) if isinstance(result, dict) else False,
                            "result_summary": result.get("result", {})
                        }
                    )
                    langfuse.flush()
                    return Response(result, status=status.HTTP_200_OK)
                except Exception as e:
                    span.update(
                        input=input_info if 'input_info' in locals() else {"workflow_name": workflow_name},
                        output={"error": str(e), "error_type": type(e).__name__},
                        level="ERROR"
                    )
                    langfuse.flush()
                    raise


class ExecuteRecipe(APIView):
    permission_classes = [IsAuthenticated, ExecutionLimitPermission]

    def post(self, request):
        _get_model_costs() # preload model costs to avoid DB hits during execution
        
        user = request.user
        data = request.data.get("data", None)
        data = json.loads(data)
        recipe_id = data["id"] if "id" in data else None
        raw_session = data.get("session_id")
        if isinstance(raw_session, str) and raw_session.strip():
            session_id = raw_session.strip()
        else:
            session_id = str(uuid.uuid4())
        
        # Extract recipe metadata
        recipe_name = "Unknown Recipe"
        exec_history_id = data.get("exec_history_id")
        resume_step = data.get("step")
        
        if recipe_id:
            try:
                recipe_obj = Recipe.objects.get(id=recipe_id)
                recipe_name = recipe_obj.name
            except Recipe.DoesNotExist:
                recipe_name = f"Recipe_{recipe_id}"
        elif exec_history_id:
            try:
                exec_obj = ExecutionHistory.objects.get(id=exec_history_id)
                recipe_name = f"Resume: {exec_obj.recipe.name if exec_obj.recipe else 'Unknown'}"
            except ExecutionHistory.DoesNotExist:
                recipe_name = f"Execution_{exec_history_id}"

        workflow_nodes_count = len(data.get("data", [])) if "data" in data else 0

        with langfuse.start_as_current_observation(
            as_type="span",
            name=f"Recipe: {recipe_name}"
        ) as span:
            with propagate_attributes(
                session_id=session_id,
                user_id=user.username,
                metadata={
                    "endpoint": "execute-recipe",
                    "username": user.username,
                    "recipe_id": recipe_id,
                    "recipe_name": recipe_name,
                    "exec_history_id": exec_history_id,
                    "resume_step": resume_step,
                    "has_file_upload": 'file' in request.FILES,
                    "has_node_overrides": bool(data.get("node_overrides")),
                    "workflow_nodes_count": workflow_nodes_count,
                    "user_full_name": f"{user.first_name} {user.last_name}".strip() or user.username,
                    "execution_type": "recipe-execution" if recipe_id else "resume-execution"
                }
            ):
                try:
                    request_logger.info(f"Interrupt upload received; handling file {request.FILES}")
                    uploaded_relative_path = None
                    if 'file' in request.FILES:
                        file = request.FILES['file']
                        safe_name = str(file.name).replace(" ", "")
                        # First save temporarily to local path
                        relative_path = Path("static") / "users" / str(user.id) / safe_name
                        absolute_path = resolve_data_path(relative_path, create=True)
                        request_logger.info(
                            "Interrupt upload received; temporarily saving file '%s' to '%s' before uploading to Azure",
                            safe_name,
                            absolute_path,
                        )
                        with open(absolute_path, 'wb+') as destination:
                            for chunk in file.chunks():
                                destination.write(chunk)
                        
                        # Upload to Azure Blob Storage
                        try:
                            request_logger.info("Uploading file to Azure Blob Storage")
                            metadata = {
                                "blob_name": f"users/{user.id}/{safe_name}",
                                "container_name": settings.AZURE_STORAGE_CONTAINER_NAME,
                                "account_name": settings.AZURE_STORAGE_ACCOUNT_NAME,
                                "account_key": settings.AZURE_STORAGE_ACCOUNT_KEY,
                                "local_path": str(absolute_path)
                            }
                            # Note: The UploadToAzureBlobTool automatically handles file overwrites 
                            # as it sets overwrite=True when calling upload_blob in its implementation
                            
                            # Create tool instance and execute it
                            tool_instance = UploadToAzureBlobTool()
                            upload_result = tool_instance._run(**metadata)
                            
                            if upload_result and upload_result.get("success", False):
                                # Use the blob URL as the path
                                uploaded_relative_path = upload_result.get("message")
                                request_logger.info(f"File successfully uploaded to Azure Blob: {uploaded_relative_path}")
                            else:
                                request_logger.error("Failed to upload file to Azure Blob Storage")
                                uploaded_relative_path = safe_name
                        except Exception as e:
                            request_logger.error(f"Error uploading to Azure Blob: {str(e)}")
                            uploaded_relative_path = safe_name
                        
                        # Update file inputs across workflow nodes
                        if uploaded_relative_path and data.get("data"):
                            resume_step_val = data.get("step")
                            for node in data["data"]:
                                node_data = node.get("data", {})
                                step_num = node_data.get("step", -1)
                                if resume_step_val and int(step_num) == int(resume_step_val):
                                    for input_param in node_data.get("input_params", []):
                                        if input_param.get("name") == "file_path":
                                            input_param["input"] = uploaded_relative_path
                                for input_param in node_data.get("input_params", []):
                                    if input_param.get("field_type") == "file" and input_param.get("input"):
                                        input_param["input"] = uploaded_relative_path

                    if recipe_id:
                        recipe = Recipe.objects.get(id=recipe_id)
                        workflow = recipe.workflow
                        exec_history = None
                        # op = {}
                        step = None
                    else:
                        exec_history = ExecutionHistory.objects.get(id=data["exec_history_id"])
                        workflow = {"nodes": data["data"]}
                        # op = ExecutionInterrupt.objects.get(exec_history=exec_history).output
                        # # converts step numbers back to ints
                        # op = {int(k): v for k, v in op.items()}
                        step = data["step"]
                        recipe = None

                    node_overrides = data.get("node_overrides")
                    if node_overrides is not None:
                        try:
                            workflow = apply_workflow_input_overrides(
                                workflow, node_overrides
                            )
                        except WorkflowOverridesValidationError as e:
                            return Response(
                                {"error": str(e)},
                                status=status.HTTP_400_BAD_REQUEST,
                            )

                    # Prepare detailed input information
                    input_info = {
                        "recipe_id": recipe_id,
                        "recipe_name": recipe_name,
                        "exec_history_id": exec_history_id,
                        "resume_step": resume_step,
                        "workflow_nodes_count": workflow_nodes_count,
                        "node_names": [node.get("data", {}).get("name", "Unknown") for node in workflow.get("nodes", [])] if isinstance(workflow, dict) else []
                    }

                    result = Engine(
                        data=workflow, 
                        recipe=recipe, 
                        user=user, 
                        execution=exec_history, 
                        start_step=step, 
                        db_used=CURRENT_DB,
                        session_id=session_id
                    )

                    span.update(
                        input=input_info,
                        output={
                            "success": result.get("success", False) if isinstance(result, dict) else False,
                            "result_summary": result.get("result", {})
                        }
                    )
                    langfuse.flush()
                    return Response({"message": result}, status=status.HTTP_200_OK)
                except Exception as e:
                    span.update(
                        input=input_info if 'input_info' in locals() else {
                            "recipe_id": recipe_id,
                            "recipe_name": recipe_name,
                            "exec_history_id": exec_history_id
                        },
                        output={"error": str(e), "error_type": type(e).__name__},
                        level="ERROR"
                    )
                    langfuse.flush()
                    raise


def _decode_json_style_unicode_escapes(s: str) -> str:
    """
    Decode literal \\uXXXX sequences in a string (as stored in DB), matching JSON rules.
    Surrogate pairs \\uD800-\\uDBFF followed by \\uDC00-\\uDFFF must be merged into one
    codepoint; decoding each half with chr() alone produces lone surrogates and breaks UTF-8.
    """
    _hex = frozenset('0123456789abcdefABCDEF')
    i, n = 0, len(s)
    parts = []
    while i < n:
        if (
            i + 5 < n
            and s[i] == '\\'
            and s[i + 1] == 'u'
            and all(s[i + k] in _hex for k in range(2, 6))
        ):
            high = int(s[i + 2 : i + 6], 16)
            if (
                0xD800 <= high <= 0xDBFF
                and i + 11 < n
                and s[i + 6 : i + 8] == '\\u'
                and all(s[i + k] in _hex for k in range(8, 12))
            ):
                low = int(s[i + 8 : i + 12], 16)
                if 0xDC00 <= low <= 0xDFFF:
                    cp = 0x10000 + ((high - 0xD800) << 10) + (low - 0xDC00)
                    parts.append(chr(cp))
                    i += 12
                    continue
            if 0xD800 <= high <= 0xDFFF:
                parts.append('\ufffd')
            else:
                parts.append(chr(high))
            i += 6
        else:
            parts.append(s[i])
            i += 1
    return ''.join(parts)


class StepwiseOpView(APIView):
    def get(self, request):
        def decode_unicode_escapes(obj):
            r"""
            Recursively decode Unicode escape sequences (\uXXXX) in string values.
            Only decodes literal \uXXXX sequences without changing the type of the
            value (i.e. a JSON string stays a string, not parsed into a dict/list).
            """
            if isinstance(obj, str):
                if '\\u' in obj:
                    try:
                        obj = _decode_json_style_unicode_escapes(obj)
                    except (ValueError, OverflowError):
                        pass
                return ''.join(
                    '\ufffd' if 0xD800 <= ord(c) <= 0xDFFF else c for c in obj
                )
            elif isinstance(obj, dict):
                return {key: decode_unicode_escapes(value) for key, value in obj.items()}
            elif isinstance(obj, list):
                return [decode_unicode_escapes(item) for item in obj]
            else:
                return obj

        id = request.query_params.get('id')
        step_number = request.query_params.get('step_number')

        executionhistory = ExecutionHistory.objects.get(id=id)
        stepwise_op = executionhistory.stepwise_op[step_number]
        
        # Decode Unicode escapes recursively
        stepwise_op = decode_unicode_escapes(stepwise_op)

        return Response({"result": stepwise_op}, status=status.HTTP_200_OK)


class TestAPI(APIView):
    def post(self, request):
        data = request.data.get("data", None)
        data = json.loads(data)

        if 'file' in request.FILES:
            file = request.FILES['file']
            user_dir = Path('static') / 'users' / str(request.user.id)
            user_dir.mkdir(parents=True, exist_ok=True)
            file_path = str(user_dir / file.name)
            with open(file_path, 'wb+') as destination:
                for chunk in file.chunks():
                    destination.write(chunk)

        return Response({"data": data, "filepath": file.name}, status=status.HTTP_200_OK)


def get_prefect_db_path():
    """Get the path to the Prefect SQLite database (for local access only)."""
    # Check for custom database path in environment
    db_path = os.getenv('PREFECT_API_DATABASE_CONNECTION_URL', '')
    if db_path and db_path.startswith('sqlite:///'):
        return db_path.replace('sqlite:///', '')
    
    # Default Prefect database location
    home_dir = Path.home()
    default_path = home_dir / '.prefect' / 'prefect.db'
    
    # Also check in current directory
    local_path = Path('prefect.db')
    if local_path.exists():
        return str(local_path)
    
    if default_path.exists():
        return str(default_path)
    
    # Return default path even if it doesn't exist (will show error)
    return str(default_path)


class PrefectDatabaseBrowser(View):
    """View to browse Prefect SQLite database tables and data."""
    
    def get(self, request):
        """Render the database browser UI."""
        # For internal tool, allow access without authentication
        # If you want to require authentication, uncomment the lines below:
        # if not request.user.is_authenticated:
        #     from django.shortcuts import redirect
        #     return redirect('/admin/login/?next=' + request.get_full_path())
        return render(request, 'prefect_db_browser.html')


class PrefectDatabaseTables(APIView):
    """API endpoint to get list of tables/entities from local SQLite database."""
    # Removed authentication requirement for internal tool access
    permission_classes = []
    
    def get(self, request):
        """Return list of Prefect tables from local SQLite database."""
        # Always use local SQLite database
        db_path = get_prefect_db_path()
        if os.path.exists(db_path):
            try:
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # Get all table names
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
                tables = [row[0] for row in cursor.fetchall()]
                
                # Get row count for each table
                table_info = []
                for table in tables:
                    cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    row_count = cursor.fetchone()[0]
                    
                    # Get column names
                    cursor.execute(f"PRAGMA table_info({table})")
                    columns = [col[1] for col in cursor.fetchall()]
                    
                    table_info.append({
                        'name': table,
                        'row_count': row_count,
                        'columns': columns,
                        'source': 'local_sqlite'
                    })
                
                conn.close()
                return JsonResponse({'tables': table_info, 'source': 'local_sqlite'}, safe=False)
            except Exception as e:
                return JsonResponse({
                    'error': f'Local database error: {str(e)}',
                    'db_path': db_path,
                    'suggested_paths': [
                        str(Path.home() / '.prefect' / 'prefect.db'),
                        'prefect.db (current directory)',
                        'Check PREFECT_API_DATABASE_CONNECTION_URL environment variable'
                    ]
                }, status=500)
        
        # If local database doesn't exist, return error with helpful message
        return JsonResponse({
            'error': f'Prefect SQLite database not found at: {db_path}',
            'db_path': db_path,
            'suggested_paths': [
                str(Path.home() / '.prefect' / 'prefect.db'),
                'prefect.db (current directory)',
                'Check PREFECT_API_DATABASE_CONNECTION_URL environment variable'
            ]
        }, status=404)


class PrefectDatabaseTableData(APIView):
    """API endpoint to get data from a specific Prefect table in local SQLite database."""
    # Removed authentication requirement for internal tool access
    permission_classes = []
    
    def get(self, request):
        """Return data from a specific Prefect table with pagination."""
        table_name = request.query_params.get('table')
        page = int(request.query_params.get('page', 1))
        per_page = int(request.query_params.get('per_page', 50))
        
        if not table_name:
            return JsonResponse({'error': 'Table name is required'}, status=400)
        
        # Always use local SQLite database
        db_path = get_prefect_db_path()
        if not os.path.exists(db_path):
            return JsonResponse({
                'error': f'Prefect SQLite database not found at: {db_path}',
                'db_path': db_path,
                'suggested_paths': [
                    str(Path.home() / '.prefect' / 'prefect.db'),
                    'prefect.db (current directory)',
                    'Check PREFECT_API_DATABASE_CONNECTION_URL environment variable'
                ]
            }, status=404)
        
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Get total count
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            total_rows = cursor.fetchone()[0]
            
            # Get column names
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = [{'name': col[1], 'type': col[2]} for col in cursor.fetchall()]
            
            # Get paginated data
            offset = (page - 1) * per_page
            cursor.execute(f"SELECT * FROM {table_name} LIMIT {per_page} OFFSET {offset}")
            rows = cursor.fetchall()
            
            # Convert rows to dictionaries
            data = []
            for row in rows:
                row_dict = {}
                for col in columns:
                    value = row[col['name']]
                    if isinstance(value, bytes):
                        value = value.decode('utf-8', errors='ignore')
                    row_dict[col['name']] = value
                data.append(row_dict)
            
            conn.close()
            total_pages = (total_rows + per_page - 1) // per_page
            
            return JsonResponse({
                'table': table_name,
                'columns': columns,
                'data': data,
                'source': 'local_sqlite',
                'pagination': {
                    'page': page,
                    'per_page': per_page,
                    'total_rows': total_rows,
                    'total_pages': total_pages
                }
            })
        except sqlite3.OperationalError as e:
            return JsonResponse({'error': f'Database error: {str(e)}'}, status=500)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)


class PrefectDatabaseQuery(APIView):
    """API endpoint to execute custom SQL queries (local database only)."""
    # Removed authentication requirement for internal tool access
    permission_classes = []
    
    def post(self, request):
        """Execute a custom SQL query on local database."""
        query = request.data.get('query', '').strip()
        
        if not query:
            return JsonResponse({'error': 'SQL query is required'}, status=400)
        
        # Security: Only allow SELECT queries (read-only)
        query_upper = query.upper().strip()
        if not query_upper.startswith('SELECT'):
            return JsonResponse({
                'error': 'Only SELECT queries are allowed for security reasons'
            }, status=400)
        
        # Additional security: Check for dangerous keywords
        dangerous_keywords = ['DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER', 'CREATE', 'TRUNCATE', 'EXEC', 'EXECUTE']
        for keyword in dangerous_keywords:
            if keyword in query_upper:
                return JsonResponse({
                    'error': f'Query contains forbidden keyword: {keyword}. Only SELECT queries are allowed.'
                }, status=400)
        
        db_path = get_prefect_db_path()
        
        if not os.path.exists(db_path):
            return JsonResponse({
                'error': f'Prefect database not found at: {db_path}',
                'db_path': db_path,
                'suggested_paths': [
                    str(Path.home() / '.prefect' / 'prefect.db'),
                    'prefect.db (current directory)',
                    'Check PREFECT_API_DATABASE_CONNECTION_URL environment variable'
                ]
            }, status=404)
        
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Execute query
            cursor.execute(query)
            
            # Get column names
            columns = [description[0] for description in cursor.description] if cursor.description else []
            
            # Fetch results
            rows = cursor.fetchall()
            
            # Convert rows to dictionaries
            data = []
            for row in rows:
                row_dict = {}
                for col in columns:
                    value = row[col]
                    # Convert bytes to string if needed
                    if isinstance(value, bytes):
                        value = value.decode('utf-8', errors='ignore')
                    row_dict[col] = value
                data.append(row_dict)
            
            conn.close()
            
            return JsonResponse({
                'query': query,
                'columns': columns,
                'data': data,
                'row_count': len(data),
                'source': 'local_sqlite'
            })
        except sqlite3.OperationalError as e:
            return JsonResponse({'error': f'SQL error: {str(e)}'}, status=500)
        except sqlite3.DatabaseError as e:
            return JsonResponse({'error': f'Database error: {str(e)}'}, status=500)
        except Exception as e:
            return JsonResponse({'error': f'Error executing query: {str(e)}'}, status=500)


class PrefectFailureWebhook(APIView):
    permission_classes = []  # No auth — Prefect can't log in as a user

    RETRIGGER_STATES = {"Crashed", "crashed", "CRASHED", "TimedOut", "timedout"}
    MAX_RETRIGGER_ATTEMPTS = 2

    def post(self, request):
        from .models import FlowRunRetrigger

        logger = logging.getLogger('prefect.webhook')

        payload = request.data
        if not payload:
            return Response({"error": "No payload received"}, status=400)

        if 'message' in payload and isinstance(payload.get('message'), str):
            try:
                flow_data = json.loads(payload['message'])
                flow_data['subject'] = payload.get('subject', '')
                payload = flow_data
            except json.JSONDecodeError:
                pass

        logic_app_url = os.getenv('LOGIC_APP_WEBHOOK_URL')
        notification_sent = False
        if logic_app_url:
            try:
                response = http_requests.post(
                    logic_app_url,
                    json=payload,
                    headers={'Content-Type': 'application/json'},
                    timeout=30
                )
                notification_sent = response.status_code in [200, 202]
            except Exception as e:
                logger.error(f"Failed to send notification to Logic App: {e}")

        flow_run_id = payload.get("flow_run_id")
        if not flow_run_id:
            flow_run_url = payload.get("flow_run_url", "")
            if "flow-run/" in flow_run_url:
                flow_run_id = flow_run_url.split("flow-run/")[-1].strip("/")

        state_value = payload.get("state", "")
        if isinstance(state_value, dict):
            state_name = state_value.get("name", "")
        else:
            state_name = payload.get("state_name", str(state_value))

        retrigger_result = {"attempted": False, "reason": "not a retrigger-eligible state"}

        if state_name in self.RETRIGGER_STATES and flow_run_id:
            retrigger_result = self._attempt_retrigger(
                flow_run_id=str(flow_run_id),
                state_name=state_name,
                payload=payload,
                db_used=CURRENT_DB,
                logger=logger,
            )
        elif not flow_run_id and state_name in self.RETRIGGER_STATES:
            retrigger_result = {"attempted": False, "reason": "flow_run_id could not be extracted from payload"}

        return Response({
            "status": "success",
            "notification_sent": notification_sent,
            "retrigger": retrigger_result,
        }, status=200)

    def _attempt_retrigger(self, flow_run_id, state_name, payload, db_used, logger):
        from .models import FlowRunRetrigger

        use_sqlite = getattr(settings, 'USE_SQLITE', False)
        if use_sqlite:
            db_used = 'default'
            logger.info(f"Local testing mode (SQLite): using 'default' database")

        retrigger_record, _created = FlowRunRetrigger.objects.using(db_used).get_or_create(
            flow_run_id=flow_run_id,
            defaults={"original_state": state_name, "retrigger_count": 0},
        )
        if not retrigger_record.can_retrigger():
            logger.warning(
                f"Flow run {flow_run_id} already retriggered {retrigger_record.retrigger_count} times, skipping."
            )
            return {"attempted": False, "reason": f"max retriggers ({retrigger_record.max_retriggers}) reached"}

        prefect_api_url = os.getenv("PREFECT_API_URL", "http://127.0.0.1:4200/api")
        try:
            fr_response = http_requests.get(
                f"{prefect_api_url}/flow_runs/{flow_run_id}",
                timeout=15,
            )
            if fr_response.status_code != 200:
                logger.error(
                    f"Could not fetch flow run {flow_run_id} from Prefect API: {fr_response.status_code}"
                )
                return {"attempted": False, "reason": "failed to fetch flow run from Prefect API"}
            flow_run_data = fr_response.json()
        except Exception as e:
            logger.error(f"Error fetching flow run from Prefect API: {e}")
            return {"attempted": False, "reason": str(e)}

        parameters = flow_run_data.get("parameters", {})
        if not parameters:
            logger.warning(f"Flow run {flow_run_id} has no parameters, cannot retrigger.")
            return {"attempted": False, "reason": "no parameters found on flow run"}

        data = parameters.get("data")
        recipe_id = parameters.get("recipe_id")
        user_id = parameters.get("user_id")
        execution_id = parameters.get("execution_id")
        start_step = parameters.get("start_step")
        flow_db_used = parameters.get("db_used", db_used)
        if use_sqlite:
            flow_db_used = 'default'

        if not data or not user_id:
            logger.warning(f"Flow run {flow_run_id} missing required params (data/user_id).")
            return {"attempted": False, "reason": "missing required parameters (data, user_id)"}

        if execution_id:
            try:
                execution = ExecutionHistory.objects.using(flow_db_used).get(id=execution_id)
                if execution.status == "In Progress":
                    execution.status = "Crashed"
                    execution.error = f"Flow run {flow_run_id} {state_name}. Auto-retriggering."
                    execution.save(using=flow_db_used)
                retrigger_record.execution = execution
                retrigger_record.recipe = execution.recipe
            except ExecutionHistory.DoesNotExist:
                pass

        if recipe_id and not retrigger_record.recipe_id:
            try:
                retrigger_record.recipe = Recipe.objects.using(flow_db_used).get(id=recipe_id)
            except Recipe.DoesNotExist:
                pass

        retrigger_record.retrigger_count += 1
        retrigger_record.save(using=db_used)

        try:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            user = User.objects.using(flow_db_used).get(id=user_id)
            recipe = Recipe.objects.using(flow_db_used).get(id=recipe_id) if recipe_id else None

            Engine(
                data=data,
                recipe=recipe,
                user=user,
                execution=None,
                start_step=start_step,
                db_used=flow_db_used,
            )
            logger.info(f"Retriggered flow run {flow_run_id}")
            return {"attempted": True, "retrigger_count": retrigger_record.retrigger_count, "result": "submitted"}
        except Exception as e:
            logger.error(f"Failed to retrigger flow run {flow_run_id}: {e}")
            return {"attempted": False, "reason": f"retrigger failed: {str(e)}"}


def _resolve_agent_from_db(agent_name, agent_type=None):
    """Look up an agent by name and return (agent_obj, resolved_type) or (None, None)."""
    if agent_type is None:
        if CustomAgent.objects.filter(name=agent_name, is_deleted=False).exists():
            agent_type = "custom-agent"
        elif CustomSupervisorAgent.objects.filter(name=agent_name, is_deleted=False).exists():
            agent_type = "custom-supervisor"
        elif CustomSequentialAgent.objects.filter(name=agent_name, is_deleted=False).exists():
            agent_type = "custom-sequential"

    if agent_type in ("custom-agent", "custom"):
        agent = (
            CustomAgent.objects.filter(name=agent_name, is_deleted=False)
            .order_by("-created_on")
            .first()
        )
        return agent, "custom-agent"
    elif agent_type == "custom-supervisor":
        agent = (
            CustomSupervisorAgent.objects.filter(name=agent_name, is_deleted=False)
            .order_by("-created_on")
            .first()
        )
        return agent, "custom-supervisor"
    elif agent_type == "custom-sequential":
        agent = (
            CustomSequentialAgent.objects.filter(name=agent_name, is_deleted=False)
            .order_by("-created_on")
            .first()
        )
        return agent, "custom-sequential"

    return None, agent_type


def _build_agent_input_schema(agent_obj, resolved_type):
    """Return a serializable schema dict describing the agent's expected inputs."""
    schema = {
        "name": agent_obj.name,
        "description": getattr(agent_obj, "description", ""),
        "agent_type": resolved_type,
    }

    if resolved_type == "custom-agent":
        params = []
        for p in (agent_obj.input_params or []):
            params.append({
                "name": p.get("name", ""),
                "title": p.get("title", p.get("name", "").replace("_", " ").title()),
                "field_type": p.get("field_type", "text"),
                "description": p.get("description", ""),
                "placeholder": p.get("placeholder", ""),
                "required": p.get("required", True),
            })
        schema["input_params"] = params
        schema["output_params"] = agent_obj.output_params or []

    elif resolved_type == "custom-supervisor":
        sup_vars = (agent_obj.supervisor_config or {}).get("input_variables", [])
        worker_vars = {}
        for w in (agent_obj.workers_config or []):
            w_name = w.get("name", "worker")
            worker_vars[w_name] = w.get("input_variables", [])
        schema["supervisor_input_variables"] = sup_vars
        schema["workers_input_variables"] = worker_vars

    elif resolved_type == "custom-sequential":
        node_vars = {}
        for n in (agent_obj.nodes_config or []):
            n_name = n.get("name", "node")
            node_vars[n_name] = n.get("input_variables", [])
        schema["nodes_input_variables"] = node_vars

    return schema


def _merge_input_variables(config_vars, payload_vars):
    """Merge caller-supplied values into a list of input_variable dicts (in-place).

    *payload_vars* is a dict mapping variable names to their values.
    Each item in *config_vars* whose ``name`` appears in *payload_vars*
    gets its ``input`` field set to the supplied value.
    """
    if not payload_vars or not isinstance(payload_vars, dict):
        return
    for var in config_vars:
        var_name = var.get("name", "")
        if var_name in payload_vars:
            var["input"] = payload_vars[var_name]


def _validate_required_params(input_params, payload, agent_name):
    """Return a JsonResponse if any required params are missing, else None."""
    missing = []
    for p in (input_params or []):
        p_name = p.get("name", "")
        if not p_name:
            continue
        if p_name == "model":
            continue
        is_required = p.get("required", True)
        if is_required and p_name not in payload:
            missing.append(p_name)
    if missing:
        return JsonResponse(
            {
                "error": "Missing required input parameters",
                "missing_params": missing,
                "agent_name": agent_name,
            },
            status=400,
        )
    return None


def _webhook_execute_recipe_orchestration(user, execute_payload):
    """Forward orchestration webhook to ``ExecuteRecipe`` (multipart ``data``)."""
    factory = APIRequestFactory()
    django_request = factory.post(
        "/api/recipes/execute",
        {"data": json.dumps(execute_payload)},
        format="multipart",
    )
    django_request.user = user
    force_authenticate(django_request, user=user)
    response = ExecuteRecipe.as_view()(django_request)
    return JsonResponse(response.data, status=response.status_code)


def _extract_last_workflow_output(response_data):
    """Collapse workflow execution output to the highest-numbered step result."""
    if not isinstance(response_data, dict):
        return response_data

    workflow_result = response_data.get("result")
    if not isinstance(workflow_result, dict):
        return response_data

    numeric_steps = []
    for step_key in workflow_result:
        if isinstance(step_key, int):
            numeric_steps.append((step_key, step_key))
            continue

        if isinstance(step_key, str) and step_key.isdigit():
            numeric_steps.append((int(step_key), step_key))

    if not numeric_steps:
        return response_data

    _, last_step_key = max(numeric_steps, key=lambda item: item[0])
    trimmed_response = dict(response_data)
    trimmed_response["result"] = workflow_result.get(last_step_key)
    return trimmed_response


def _webhook_execute_workflow_orchestration(user, execute_payload):
    """Forward workflow orchestration webhook to ``ExecuteWorkflow`` (JSON)."""
    factory = APIRequestFactory()
    django_request = factory.post(
        "/api/recipes/execute/workflow",
        execute_payload,
        format="json",
    )
    django_request.user = user
    force_authenticate(django_request, user=user)
    response = ExecuteWorkflow.as_view()(django_request)
    response_data = _extract_last_workflow_output(response.data)
    return JsonResponse(response_data, status=response.status_code)


def _extract_workflow_from_webhook_payload(payload):
    """Accept either {"workflow": {...}} or legacy top-level workflow payload."""
    wf = payload.get("workflow")
    if isinstance(wf, dict):
        return wf

    if isinstance(payload.get("nodes"), list):
        exclude_keys = {
            "username",
            "password",
            "node_overrides",
            "session_id",
            "file_placements",
            "recipe_id",
        }
        return {k: v for k, v in payload.items() if k not in exclude_keys}

    return None


@csrf_exempt
def webhook(request, action):
    # --- GET: schema discovery for agents ---
    if request.method == "GET" and action == "agent":
        agent_name = request.GET.get("name")
        if not agent_name:
            return JsonResponse(
                {"error": "name query parameter is required", "agent_name": None},
                status=400,
            )
        agent_type_hint = request.GET.get("agent_type", None)
        agent_obj, resolved_type = _resolve_agent_from_db(agent_name, agent_type_hint)
        if agent_obj is None:
            return JsonResponse(
                {"error": f"Agent '{agent_name}' not found", "agent_name": agent_name},
                status=404,
            )
        return JsonResponse(_build_agent_input_schema(agent_obj, resolved_type))

    if request.method == "GET" and action == "orchestration":
        recipe_id = request.GET.get("recipe_id")
        if not recipe_id:
            return JsonResponse(
                {"error": "recipe_id query parameter is required"},
                status=400,
            )
        username = request.GET.get("username")
        password = request.GET.get("password")
        user = (
            authenticate(username=username, password=password)
            if username and password
            else None
        )
        if not user:
            return JsonResponse(
                {"error": "Invalid or missing credentials"},
                status=401,
            )
        try:
            recipe = Recipe.objects.get(
                id=recipe_id, author=user, is_deleted=False
            )
        except (Recipe.DoesNotExist, ValueError):
            return JsonResponse(
                {"error": f"Recipe '{recipe_id}' not found or not owned by user"},
                status=404,
            )
        schema = build_orchestration_schema_from_workflow(recipe.workflow or {})
        return JsonResponse(
            {
                "recipe_id": recipe.id,
                "recipe_name": recipe.name,
                **schema,
            }
        )

    if request.method != "POST":
        return JsonResponse(
            {"error": "POST or GET (agent/orchestration schema) only"},
            status=405,
        )

    # Multipart orchestration: JSON credentials + recipe in form field
    # ``payload`` (or ``data``); files in separate parts. Uploads use
    # ``process_orchestration_file_placements`` (``user_files`` storage).
    if (
        action == "orchestration"
        and "multipart/form-data" in (request.content_type or "").lower()
    ):
        raw_payload = request.POST.get("payload") or request.POST.get("data")
        if not raw_payload:
            return JsonResponse(
                {
                    "error": (
                        "Multipart orchestration requires form field "
                        "'payload' (JSON string); optional alias 'data'"
                    ),
                },
                status=400,
            )
        try:
            payload = json.loads(raw_payload)
        except Exception:
            return JsonResponse(
                {"error": "Invalid JSON in payload field"},
                status=400,
            )

        username = payload.get("username")
        password = payload.get("password")
        user = None
        if username and password:
            user = authenticate(username=username, password=password)
            if not user:
                return JsonResponse({"error": "Invalid credentials"}, status=401)

        recipe_id = payload.get("recipe_id")
        if not recipe_id:
            return JsonResponse(
                {"error": "recipe_id is required for orchestration"},
                status=400,
            )
        if not user:
            return JsonResponse(
                {
                    "error": (
                        "username and password are required for orchestration"
                    ),
                },
                status=401,
            )

        merged_nv, err = process_orchestration_file_placements(request, user, payload)
        if err is not None:
            return err

        execute_payload = {"id": recipe_id}
        if merged_nv is not None:
            execute_payload["node_overrides"] = merged_nv
        if payload.get("session_id") is not None:
            execute_payload["session_id"] = str(payload["session_id"])

        return _webhook_execute_recipe_orchestration(user, execute_payload)

    if (
        action == "orchestrationworkflow"
        and "multipart/form-data" in (request.content_type or "").lower()
    ):
        raw_payload = request.POST.get("payload") or request.POST.get("data")
        if not raw_payload:
            return JsonResponse(
                {
                    "error": (
                        "Multipart orchestrationworkflow requires form field "
                        "'payload' (JSON string); optional alias 'data'"
                    ),
                },
                status=400,
            )
        try:
            payload = json.loads(raw_payload)
        except Exception:
            return JsonResponse(
                {"error": "Invalid JSON in payload field"},
                status=400,
            )

        username = payload.get("username")
        password = payload.get("password")
        user = None
        if username and password:
            user = authenticate(username=username, password=password)
            if not user:
                return JsonResponse({"error": "Invalid credentials"}, status=401)

        workflow = _extract_workflow_from_webhook_payload(payload)
        if workflow is None:
            recipe_id = payload.get("recipe_id")
            if recipe_id is not None and user is not None:
                try:
                    recipe = Recipe.objects.get(
                        id=recipe_id, author=user, is_deleted=False
                    )
                    workflow = recipe.workflow or {}
                except (Recipe.DoesNotExist, ValueError):
                    return JsonResponse(
                        {
                            "error": (
                                f"Recipe '{recipe_id}' not found or not owned by user"
                            )
                        },
                        status=404,
                    )
        if not isinstance(workflow, dict):
            return JsonResponse(
                {
                    "error": (
                        "workflow is required for orchestrationworkflow "
                        "(send {workflow:{...}} or top-level nodes, or provide recipe_id)"
                    )
                },
                status=400,
            )
        if not user:
            return JsonResponse(
                {
                    "error": (
                        "username and password are required for orchestrationworkflow"
                    ),
                },
                status=401,
            )

        merged_nv, err = process_orchestration_file_placements(request, user, payload)
        if err is not None:
            return err

        execute_payload = {"workflow": workflow}
        if merged_nv is not None:
            execute_payload["node_overrides"] = merged_nv
        if payload.get("session_id") is not None:
            execute_payload["session_id"] = str(payload["session_id"])

        return _webhook_execute_workflow_orchestration(user, execute_payload)

    if (
        action == "agent"
        and "multipart/form-data" in (request.content_type or "").lower()
    ):
        # Build payload dict from POST fields.
        # Attempt JSON decode so callers can pass chat_history / input_variables
        # as serialised JSON strings in individual form fields.
        payload = {}
        for key, value in request.POST.items():
            try:
                payload[key] = json.loads(value)
            except (json.JSONDecodeError, TypeError):
                payload[key] = value
        
        username = payload.get("username")
        password = payload.get("password")
        user = None
        if username and password:
            user = authenticate(username=username, password=password)
            if not user:
                return JsonResponse({"error": "Invalid credentials"}, status=401)

        agent_name = payload.get("name")
        user_input = payload.get("user_input", "")
        if not agent_name:
            return JsonResponse(
                {"error": "name is required for agent execution", "agent_name": None},
                status=400,
            )

        agent_type = payload.get("agent_type", None)
        post_data = {"name": agent_name, "user_input": user_input}

        if "chat_history" in payload:
            post_data["chat_history"] = (
                json.dumps(payload["chat_history"])
                if isinstance(payload["chat_history"], (dict, list))
                else payload["chat_history"]
            )

        if "session_id" in payload:
            post_data["session_id"] = payload["session_id"]

        resolved_agent, resolved_type = _resolve_agent_from_db(agent_name, agent_type)
        agent_type = resolved_type or agent_type

        if agent_type in ("custom-agent", "custom"):
            custom_agent = resolved_agent
            if not custom_agent:
                return JsonResponse(
                    {"error": f"Custom agent '{agent_name}' not found", "agent_name": agent_name},
                    status=404,
                )

            validation_err = _validate_required_params(
                custom_agent.input_params, payload, agent_name,
            )
            if validation_err:
                return validation_err

            post_data["agent_type"] = "custom-agent"
            post_data["input_variables"] = json.dumps(custom_agent.input_params)
            post_data["rules"] = json.dumps(custom_agent.rules)
            post_data["outputType"] = json.dumps(custom_agent.output_params)
            post_data["system_prompt"] = custom_agent.system_prompt
            post_data["tools"] = json.dumps(custom_agent.tools)
            post_data["use_mcp_tools"] = str(custom_agent.use_mcp_tools).lower()
            post_data["mcp_tools"] = json.dumps(custom_agent.mcp_tools)
            if custom_agent.guardrails:
                post_data["guardrails"] = json.dumps(custom_agent.guardrails)

            for param in custom_agent.input_params:
                param_name = param.get("name", "")
                field_type = param.get("field_type", "text")

                if field_type == "file":
                    # Actual file object must go under the "file" key (what ExecuteAgent reads
                    # from request.FILES["file"]). The named param keeps the plain filename string.
                    if param_name in request.FILES:
                        uploaded = request.FILES[param_name]
                        post_data["file"] = uploaded
                        post_data[param_name] = uploaded.name
                        post_data["file_path"] = uploaded.name
                    elif "file" in request.FILES:
                        uploaded = request.FILES["file"]
                        post_data["file"] = uploaded
                        file_val = payload.get(param_name) or payload.get("file_path") or uploaded.name
                        post_data[param_name] = file_val
                        post_data["file_path"] = file_val
                    else:
                        # No actual file uploaded — fall back to string path
                        file_val = payload.get(param_name) or payload.get("file_path")
                        if file_val:
                            post_data["file_path"] = file_val
                            post_data[param_name] = file_val

            if "model" in payload:
                post_data["model"] = payload["model"]

        elif agent_type == "custom-supervisor":
            sup_agent = resolved_agent
            if not sup_agent:
                return JsonResponse(
                    {"error": f"Supervisor agent '{agent_name}' not found", "agent_name": agent_name},
                    status=404,
                )

            sup_config = sup_agent.supervisor_config or {}
            workers_config = sup_agent.workers_config or []

            caller_vars = payload.get("input_variables", {})
            if caller_vars and isinstance(caller_vars, dict):
                _merge_input_variables(sup_config.get("input_variables", []), caller_vars)
                for worker in workers_config:
                    _merge_input_variables(worker.get("input_variables", []), caller_vars)

            post_data["agent_type"] = "custom-supervisor"
            post_data["supervisor_config"] = json.dumps(sup_config)
            post_data["workers_config"] = json.dumps(workers_config)
            post_data["max_iterations"] = str(sup_agent.max_iterations)
            post_data["logging_config"] = json.dumps(sup_agent.logging_config)

        elif agent_type == "custom-sequential":
            seq_agent = resolved_agent
            if not seq_agent:
                return JsonResponse(
                    {"error": f"Sequential agent '{agent_name}' not found", "agent_name": agent_name},
                    status=404,
                )

            nodes_config = seq_agent.nodes_config or []

            caller_vars = payload.get("input_variables", {})
            if caller_vars and isinstance(caller_vars, dict):
                for node in nodes_config:
                    _merge_input_variables(node.get("input_variables", []), caller_vars)

            post_data["agent_type"] = "custom-sequential"
            post_data["nodes_config"] = json.dumps(nodes_config)
            post_data["logging_config"] = json.dumps(seq_agent.logging_config)

        else:
            skip_keys = {"username", "password", "name", "user_input", "chat_history", "session_id"}
            for key, value in payload.items():
                if key not in skip_keys:
                    post_data[key] = (
                        json.dumps(value) if isinstance(value, (dict, list)) else value
                    )
        print("Post data: ", post_data)
        factory = APIRequestFactory()
        django_request = factory.post(
            "/api/agents/execute",
            post_data,
            format="multipart",
        )
        django_request.user = user
        force_authenticate(django_request, user=user)

        response = ExecuteAgent.as_view()(django_request)

        return HttpResponse(
            json.dumps(response.data, default=str),
            content_type="application/json",
            status=response.status_code,
        )

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    username = payload.get("username")
    password = payload.get("password")

    user = None
    if username and password:
        user = authenticate(username=username, password=password)
        if not user:
            return JsonResponse({"error": "Invalid credentials"}, status=401)

    if action == "orchestration":
        recipe_id = payload.get("recipe_id")
        if not recipe_id:
            return JsonResponse(
                {"error": "recipe_id is required for orchestration"},
                status=400,
            )
        if not user:
            return JsonResponse(
                {"error": "username and password are required for orchestration"},
                status=401,
            )
        execute_payload = {"id": recipe_id}
        if payload.get("node_overrides") is not None:
            execute_payload["node_overrides"] = payload["node_overrides"]
        if payload.get("session_id") is not None:
            execute_payload["session_id"] = str(payload["session_id"])

        return _webhook_execute_recipe_orchestration(user, execute_payload)

    if action == "orchestrationworkflow":
        workflow = _extract_workflow_from_webhook_payload(payload)
        if workflow is None:
            recipe_id = payload.get("recipe_id")
            if recipe_id is not None and user is not None:
                try:
                    recipe = Recipe.objects.get(
                        id=recipe_id, author=user, is_deleted=False
                    )
                    workflow = recipe.workflow or {}
                except (Recipe.DoesNotExist, ValueError):
                    return JsonResponse(
                        {
                            "error": (
                                f"Recipe '{recipe_id}' not found or not owned by user"
                            )
                        },
                        status=404,
                    )
        if not isinstance(workflow, dict):
            return JsonResponse(
                {
                    "error": (
                        "workflow is required for orchestrationworkflow "
                        "(send {workflow:{...}} or top-level nodes, or provide recipe_id)"
                    )
                },
                status=400,
            )
        if not user:
            return JsonResponse(
                {
                    "error": "username and password are required for orchestrationworkflow"
                },
                status=401,
            )

        execute_payload = {"workflow": workflow}
        if payload.get("node_overrides") is not None:
            execute_payload["node_overrides"] = payload["node_overrides"]
        if payload.get("session_id") is not None:
            execute_payload["session_id"] = str(payload["session_id"])

        return _webhook_execute_workflow_orchestration(user, execute_payload)

    if action == "agent":
        agent_name = payload.get("name")
        user_input = payload.get("user_input", "")
        if not agent_name:
            return JsonResponse(
                {"error": "name is required for agent execution", "agent_name": None},
                status=400,
            )

        agent_type = payload.get("agent_type", None)
        post_data = {"name": agent_name, "user_input": user_input}

        if "chat_history" in payload:
            post_data["chat_history"] = (
                json.dumps(payload["chat_history"])
                if isinstance(payload["chat_history"], (dict, list))
                else payload["chat_history"]
            )

        if "session_id" in payload:
            post_data["session_id"] = payload["session_id"]

        resolved_agent, resolved_type = _resolve_agent_from_db(agent_name, agent_type)
        agent_type = resolved_type or agent_type

        if agent_type in ("custom-agent", "custom"):
            custom_agent = resolved_agent
            if not custom_agent:
                return JsonResponse(
                    {"error": f"Custom agent '{agent_name}' not found", "agent_name": agent_name},
                    status=404,
                )

            validation_err = _validate_required_params(
                custom_agent.input_params, payload, agent_name,
            )
            if validation_err:
                return validation_err

            post_data["agent_type"] = "custom-agent"
            post_data["input_variables"] = json.dumps(custom_agent.input_params)
            post_data["rules"] = json.dumps(custom_agent.rules)
            post_data["outputType"] = json.dumps(custom_agent.output_params)
            post_data["system_prompt"] = custom_agent.system_prompt
            post_data["tools"] = json.dumps(custom_agent.tools)
            post_data["use_mcp_tools"] = str(custom_agent.use_mcp_tools).lower()
            post_data["mcp_tools"] = json.dumps(custom_agent.mcp_tools)
            if custom_agent.guardrails:
                post_data["guardrails"] = json.dumps(custom_agent.guardrails)

            for param in custom_agent.input_params:
                param_name = param.get("name", "")
                field_type = param.get("field_type", "text")

                if field_type == "file":
                    file_val = payload.get(param_name) or payload.get("file_path")
                    if file_val:
                        post_data["file_path"] = file_val
                        post_data[param_name] = file_val
                elif param_name in payload:
                    post_data[param_name] = payload[param_name]

            if "model" in payload:
                post_data["model"] = payload["model"]

        elif agent_type == "custom-supervisor":
            sup_agent = resolved_agent
            if not sup_agent:
                return JsonResponse(
                    {"error": f"Supervisor agent '{agent_name}' not found", "agent_name": agent_name},
                    status=404,
                )

            sup_config = sup_agent.supervisor_config or {}
            workers_config = sup_agent.workers_config or []

            caller_vars = payload.get("input_variables", {})
            if caller_vars and isinstance(caller_vars, dict):
                _merge_input_variables(sup_config.get("input_variables", []), caller_vars)
                for worker in workers_config:
                    _merge_input_variables(worker.get("input_variables", []), caller_vars)

            post_data["agent_type"] = "custom-supervisor"
            post_data["supervisor_config"] = json.dumps(sup_config)
            post_data["workers_config"] = json.dumps(workers_config)
            post_data["max_iterations"] = str(sup_agent.max_iterations)
            post_data["logging_config"] = json.dumps(sup_agent.logging_config)

        elif agent_type == "custom-sequential":
            seq_agent = resolved_agent
            if not seq_agent:
                return JsonResponse(
                    {"error": f"Sequential agent '{agent_name}' not found", "agent_name": agent_name},
                    status=404,
                )

            nodes_config = seq_agent.nodes_config or []

            caller_vars = payload.get("input_variables", {})
            if caller_vars and isinstance(caller_vars, dict):
                for node in nodes_config:
                    _merge_input_variables(node.get("input_variables", []), caller_vars)

            post_data["agent_type"] = "custom-sequential"
            post_data["nodes_config"] = json.dumps(nodes_config)
            post_data["logging_config"] = json.dumps(seq_agent.logging_config)

        else:
            skip_keys = {"username", "password", "name", "user_input", "chat_history", "session_id"}
            for key, value in payload.items():
                if key not in skip_keys:
                    post_data[key] = (
                        json.dumps(value) if isinstance(value, (dict, list)) else value
                    )

        factory = APIRequestFactory()
        django_request = factory.post(
            "/api/agents/execute",
            post_data,
            format="multipart",
        )
        django_request.user = user
        force_authenticate(django_request, user=user)

        response = ExecuteAgent.as_view()(django_request)

        return HttpResponse(
            json.dumps(response.data, default=str),
            content_type="application/json",
            status=response.status_code,
        )

    return JsonResponse(
        {"error": f"unknown action: {action}"},
        status=404,
    )

class ExecutionHistorySearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = request.query_params.get("q", "").strip()
        if not query:
            return Response(
                {"error": "q query parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        limit = min(int(request.query_params.get("limit", 10)), 50)
        status_filter = request.query_params.get("status", None)

        from .search_service import search_executions
        try:
            hits = search_executions(
                query=query,
                user_id=request.user.id,
                limit=limit,
                status=status_filter,
            )
        except Exception as e:
            request_logger.warning(f"Execution history search failed: {e}")
            return Response(
                {"error": "Search service unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Enrich with full execution history detail (re-fetch from DB for accuracy)
        execution_ids = [h["execution_id"] for h in hits]
        executions_by_id = {
            e.id: e
            for e in ExecutionHistory.objects.filter(id__in=execution_ids)
                                             .select_related("recipe")
                                             .only("id", "recipe_id", "status", "error", "executed_at", "completed_at")
        }

        results = []
        for hit in hits:
            exec_obj = executions_by_id.get(hit["execution_id"])
            if exec_obj is None:
                continue
            results.append({
                "id":              exec_obj.id,
                "recipe_id":       exec_obj.recipe_id,
                "recipe_name":     hit["recipe_name"],
                "status":          exec_obj.status,
                "error":           exec_obj.error,
                "executed_at":     exec_obj.executed_at,
                "completed_at":    exec_obj.completed_at,
                "relevance_score": hit["score"],
            })

        return Response(results, status=status.HTTP_200_OK)