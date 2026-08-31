from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.db.models import Sum, Count
from django.contrib.auth import get_user_model
from django.db import transaction
import django
import os
import sys

# Ensure the Django settings module is set above the below dependencies
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

import asyncio
from prefect import get_client
import operator
from prefect import get_run_logger
from administration.models import UserAccess, TokenUsage, Agent
from recipes.models import ExecutionHistory, ExecutionInterrupt
from hub.core.toolkit.tools.SendEmailTool import SendEmailTool
from hub.schemas.agents_schemas import BaseInput
from hub.main import main
from prefect.futures import wait
from prefect import flow, task
from dataclasses import dataclass
import json
from typing import Dict, Any, List, Optional, Set, Tuple
from datetime import datetime, timedelta
import logging
import traceback
import re
from prefect.schedules import RRule
from config.settings import WORK_POOL_NAME,SERVER_WORK_DIR
from recipes.models import Recipe


OPERATORS = {
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne
}

User = get_user_model()


@dataclass
class Step:
    step_number: int
    dependencies: Set[int]
    data: Dict[str, Any]


class DependencyGraph:
    def __init__(self):
        self.steps: Dict[int, Step] = {}
        self.completed_steps: Set[int] = set()

    def add_step(self, step_number: int, dependencies: Set[int], data: Dict[str, Any]):
        self.steps[step_number] = Step(step_number, dependencies, data)

    def get_ready_steps(self) -> List[Step]:
        """Return steps whose dependencies are all completed"""
        return [
            step for step in self.steps.values()
            if step.step_number not in self.completed_steps
            and step.dependencies.issubset(self.completed_steps)
        ]

    def mark_completed(self, step_number: int):
        self.completed_steps.add(step_number)

    def all_completed(self) -> bool:
        return len(self.completed_steps) == len(self.steps)


class ParallelWorkflowEngine:
    taskName = "Default"

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def extract_dependencies(self, text: str) -> Set[int]:
        """Extract step numbers from strings containing #n references"""
        if not text:
            return set()
        matches = re.findall(r'#(\d+)', text)
        return {int(match) for match in matches}

    def build_dependency_graph(self, data: Dict[str, List]) -> DependencyGraph:
        """Build a graph of step dependencies"""
        graph = DependencyGraph()

        for node in data["nodes"]:
            step_data = node["data"]
            step_number = step_data["step"]
            dependencies = set()

            # Check user input dependencies
            if step_data["user_input"]:
                dependencies.update(
                    self.extract_dependencies(step_data["user_input"]))

            # Check input param dependencies
            for input_param in step_data["input_params"]:
                if input_param.get("input"):
                    dependencies.update(
                        self.extract_dependencies(input_param["input"]))

            graph.add_step(step_number, dependencies, step_data)

            # If the current node has an interrupt flag, stop processing additional nodes
            if step_data.get("interrupt", False):
                break

        return graph

    @task
    def send_secure_email(self, user, flow_id: int, exec_id: int) -> str:
        """Generate secure email link for workflow interrupts"""
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        secure_link = f"https://agenthub.c5ailabs.com/recipe/inactive/flowhistory/{flow_id}/{exec_id}"
        return (
            f"Your input is needed to proceed with the recipe. Please click below:\n\n"
            f"{secure_link}\n\n"
            "Thank you for your prompt attention to this matter.\n\n"
        )

    @task
    def replace_output(self, ip: str, exec_history, field_type: str, db_used) -> str:
        """Replace output placeholders with actual values"""
        if not exec_history:
            return '' if field_type != 'json' else {}

        # ensure we always fetch fresh history from DB (workers may update it)
        history = ExecutionHistory.objects.using(db_used).get(id=exec_history.id)

        if field_type == "json":
            try:
                op_index = int(ip.replace("#", ""))
                return history.stepwise_op.get(str(op_index), "")
            except Exception:
                return {}

        ip_list = re.split(r"(#\d+)", ip)
        for index, ip_split in enumerate(ip_list):
            if "#" in ip_split:
                op_index = int(ip_split.replace("#", ""))
                ip_list[index] = history.stepwise_op.get(str(op_index), "")
        return ''.join(ip_list)

    @task
    def handle_execution_history(self, process: str, **kwargs) -> Any:
        """Handle different execution history operations"""
        from recipes.models import Recipe  # Import here to avoid circular imports
        db_used = kwargs.get("db_used")
        # Use select_for_update when writing to avoid race conditions
        if process == "create":
            # Get recipe from ID if an ID was passed
            recipe_id = kwargs.get("recipe_id") or kwargs.get("recipe")

            if isinstance(recipe_id, int):
                recipe = Recipe.objects.using(db_used).get(id=recipe_id)
            else:
                recipe = kwargs["recipe"]

            return ExecutionHistory.objects.using(db_used).create(
                recipe=recipe,
                status='In Progress',
                error='',
                recipe_data=kwargs["data"],
                stepwise_status=[],
                stepwise_op={},
            )

        if process == "record":
            # Get execution from ID if needed
            execution_id = kwargs.get(
                "execution_id") or kwargs.get("execution")
            if isinstance(execution_id, int):
                # Lock the row for update to avoid race conditions with workers
                execution = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution_id)
            else:
                execution = kwargs["execution"]

            # Update fields
            execution.status = kwargs.get("status", execution.status)
            execution.completed_at = datetime.now()

            # merge or set stepwise_status
            provided_stepwise_status = kwargs.get("stepwise_status")
            if provided_stepwise_status is not None:
                execution.stepwise_status = provided_stepwise_status

            # If caller provided a consolidated stepwise_op, set it; otherwise keep DB value
            provided_op = kwargs.get("op", None)
            if provided_op is not None:
                execution.stepwise_op = provided_op

            try:
                token_queryset = TokenUsage.objects.using(db_used).filter(
                    execution_id=execution.id
                ).aggregate(total_tokens=Sum("token_count"))

                execution.tokens_used = token_queryset["total_tokens"] or 0
            except Exception as e:
                self.logger.error(f"Error calculating tokens: {e}")
                execution.tokens_used = 0

            execution.save(using=db_used)
            return True

        if process == "error":
            # Get execution from ID if needed
            execution_id = kwargs.get(
                "execution_id") or kwargs.get("execution")
            if isinstance(execution_id, int):
                execution = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution_id)
            else:
                execution = kwargs["execution"]

            execution.status = kwargs.get("status", execution.status)
            execution.error = kwargs.get("error", execution.error)
            execution.traceback = kwargs.get("traceback_", execution.traceback)
            execution.completed_at = datetime.now()

            provided_stepwise_status = kwargs.get("stepwise_status")
            if provided_stepwise_status is not None:
                execution.stepwise_status = provided_stepwise_status

            provided_op = kwargs.get("op", None)
            if provided_op is not None:
                execution.stepwise_op = provided_op

            try:
                token_queryset = TokenUsage.objects.using(db_used).filter(
                    execution_id=execution.id
                ).aggregate(total_tokens=Sum("token_count"))
                execution.tokens_used = token_queryset["total_tokens"] or 0
            except Exception as e:
                self.logger.error(f"Error calculating tokens: {e}")
                execution.tokens_used = 0

            execution.save(using=db_used)

    def process_step(self, step: Step, db_used: str,
                     user_id: int, recipe_id: Optional[int] = None,
                     execution_id: Optional[int] = None, stepwise_status: Optional[Any] = None, 
                     task_name: str = "unnamed", step_number: int = 0) -> Dict[str, Any]:
        """Process a single workflow step - will be picked up by available workers"""
        try:
            print(
                f'Worker executing step {step_number} ({task_name}) at {datetime.now()}')

            from recipes.models import Recipe  # Import here to avoid circular imports

            user = User.objects.using(db_used).get(id=user_id)
            recipe = Recipe.objects.using(db_used).get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.using(db_used).get(id=execution_id) if execution_id else None
            # TODO create execution history here if it doesnt exsist

            step_data = step.data

            logger = get_run_logger()

            agent_name = step_data["name"]

            final_condition = True

            for condition in step_data.get("conditions", []):
                op_func = OPERATORS.get(condition["operator"])
                if not op_func:
                    print(f"Unknown operator: {condition['operator']}")
                    continue

                left_operand = condition["left_operand"]
                right_operand = condition["right_operand"]

                # Evaluate condition
                result = op_func(left_operand, right_operand)
                print(
                    f"Evaluating: {left_operand} {condition['operator']} {right_operand} → {result}")

                if not result:
                    print(
                        f"Step {step_data['step']} skipped due to condition failure.")
                    final_condition = False
                    break

            if not final_condition:
                return {
                    "step": step_data["step"],
                    "status": "skipped",
                    "metainfo": {"reason": "Condition not met"}
                }

            # Handle interrupts
            if step_data.get("interrupt", False):
                link = self.send_secure_email(
                    user, flow_id=recipe.id, exec_id=execution.id)
                email_tool = SendEmailTool()
                email_tool._run(
                    subject=f'Input Required for {recipe.name}',
                    body=link,
                    to_email=user.email
                )

                return {
                    "step": step_data["step"],
                    "status": "interrupted",
                    "metainfo": {},
                }

            # Prepare metadata
            metadata = {
                "mode": "single",
                "chat_history": [],
                "rules": step_data.get("rules", {}),
                "outputType": step_data.get("outputType", None),
                "tools": step_data.get("tools", []),
            }
            metadata["user_id"] = user_id
            # Process input parameters
            input_vars = []
            for input_param in step_data["input_params"]:
                ip = input_param.get("input")
                if not ip:
                    metadata[input_param["name"]] = ""
                elif "#" in ip:
                    result = self.replace_output(ip, execution, input_param["field_type"], db_used)
                    metadata[input_param["name"]] = result
                    input_vars.append(
                        {"name": input_param["name"], "input": result})
                else:
                    input_vars.append(
                        {"name": input_param["name"], "input": ip})
                    metadata[input_param["name"]] = ip

            # Process user input
            user_ip = self.replace_output(step_data["user_input"], execution, "text", db_used) if "#" in step_data["user_input"] else step_data["user_input"]

            # CUSTOM AGENT
            if "agent_type" in step_data:
                if step_data["agent_type"] == "custom":
                    agent_name = "SkeletonAgent"
                    metadata["system_prompt"] = step_data["system_prompt"]
                    metadata["input_variables"] = input_vars

                    input_params = metadata["input_variables"]
                    model = None
                    for i, ip_obj in enumerate(input_params):
                        if ip_obj["name"] in metadata:
                            if ip_obj["name"] != "model":
                                ip_obj["input"] = metadata[ip_obj["name"]]
                            else:
                                model = ip_obj
                                index = i

                    if model:
                        del input_params[index]
                        metadata["model"] = model
                    metadata["input_variables"] = input_params

            # Create and execute input payload
            input_payload = BaseInput(
                sender="1f23a2b7-97e3-4cfe-b6e0-1f0af3ca2d51",
                type=step_data["type"],
                name=agent_name,
                user_input=user_ip,
                metadata=metadata
            )

            result = main(input_payload)

            if result["success"]:
                if step_data["type"] == "agents":
                    agent = Agent.objects.using(db_used).get(name=agent_name)
                    token_usage_data = {
                        "user": user,
                        "agent": agent,
                        "cost": result["metainfo"].get("total_cost", 0),
                        "token_count": result["metainfo"].get("total_tokens", 0),
                        "status": True,
                    }
                    if recipe:
                        token_usage_data["recipe"] = recipe
                    if execution:
                        token_usage_data["execution"] = execution
                    TokenUsage.objects.using(db_used).create(**token_usage_data)

                # Update execution history with stepwise operation
                # Atomic Transaction to ensure stepwise_op is updated correctly
                with transaction.atomic(using=db_used):
                    history = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution.id)
                    stepwise_op = history.stepwise_op or {}
                    stepwise_op[str(step_data["step"])] = result["message"]
                    history.stepwise_op = stepwise_op
                    history.save(using=db_used)

                return {
                    "step": step_data["step"],
                    "status": "success",
                    "metainfo": result["metainfo"],
                    "output": result["message"]
                }
            else:
                if step_data["type"] == "agents":
                    agent = Agent.objects.using(db_used).get(name=agent_name)
                    TokenUsage.objects.using(db_used).create(
                        user=user, agent=agent, status=False
                    )
                raise Exception(
                    f'{step_data["name"]} failed: {result["message"]}'
                )

        except Exception as e:

            self.logger.error(f"Step processing error: {e}")

            traceback_ = traceback.format_exc()

            # Ensure stepwise_status is a list and append failure
            if stepwise_status is None:
                stepwise_status = []

            stepwise_status.append({
                "step": step_data["step"],
                "status": "failed",
                "metainfo": str(e),
            })

            # Pass current DB state of stepwise_op into error save so we don't lose per-step outputs
            current_op = None
            try:
                current_history = ExecutionHistory.objects.using(db_used).get(id=execution_id)
                current_op = current_history.stepwise_op
            except Exception:
                current_op = {}

            self.handle_execution_history(
                process="error",
                execution_id=execution_id,
                status='Failed',
                error=str(e),
                traceback_=traceback_,
                stepwise_status=stepwise_status,
                op=current_op,
                db_used=db_used
            )

            error_result = {
                "step": step_data["step"],
                "status": "failed",
                "metainfo": str(e),
                "output": None
            }

            raise e

    @flow(log_prints=True)
    def execute_workflow(self, data: Dict[str, List], db_used: str,
                         recipe_id: Optional[int] = None, user_id: Optional[int] = None,
                         execution_id: Optional[int] = None, start_step=None, Priority=1) -> Dict[str, Any]:
        """Execute workflow with dependency-aware parallel processing"""
        from prefect import get_run_logger
        from recipes.models import Recipe  # Import here to avoid circular imports

        logger = get_run_logger()
        logger.info(
            "Starting workflow execution with work queue: %s", WORK_POOL_NAME)

        stepwise_status = []
        tokens_consumed = 0
        status = 'Completed'

        try:
            user = User.objects.using(db_used).get(id=user_id) if user_id else None
            recipe = Recipe.objects.using(db_used).get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.using(db_used).get(
                id=execution_id) if execution_id else None

            # Initialize execution if needed
            if recipe and not execution:
                execution = self.handle_execution_history(
                    process="create", recipe=recipe, data=data, db_used=db_used
                )
            elif execution:
                # mark in progress and ensure we refresh from DB to get latest op
                execution.status = "In Progress"
                execution.save(using=db_used)

            # Get user access
            user_access = UserAccess.objects.using(db_used).get(user=user)

            # ---------PROCESS START STEP-----------------
            if start_step:
                nodes_to_keep = []
                for step_node in data["nodes"]:
                    step = step_node["data"]
                    if step["step"] < start_step:
                        stepwise_status.append(
                            {"step": step["step"],
                                "status": "success", "metainfo": {}}
                        )
                    else:
                        nodes_to_keep.append(step_node)
                data["nodes"] = nodes_to_keep

            # Build dependency graph
            graph = self.build_dependency_graph(data)

            print("GRAPH IS READY")

            # Process steps respecting dependencies
            while not graph.all_completed():
                # Get steps that are ready to execute
                ready_steps = graph.get_ready_steps()

                if not ready_steps:
                    # This should never happen in a valid DAG
                    raise Exception("Circular dependency detected")

                # Submit tasks to worker queue for parallel execution
                futures = []
                step_to_future_map = {}

                logger.info(
                    f"Submitting {len(ready_steps)} tasks for parallel execution by workers")

                for step in ready_steps:
                    step_num = step.step_number
                    task_name = step.data["name"]

                    # Create a unique task name for this run
                    unique_task_id = f"{task_name}_{step_num}_{datetime.now().timestamp()}"

                    def named_process_step(*args, **kwargs):
                        print(f"Executing task: {task_name}")
                        return self.process_step(*args, **kwargs)

                    named_process_step.__name__ = f"{recipe.name}_{task_name}_{datetime.now().timestamp()}" if recipe else f"process_{task_name}_{datetime.now().timestamp()}"
                    dynamic_task = task(task_run_name=unique_task_id, log_prints=True)(named_process_step)

                    # Submit the task to be picked up by a worker
                    future = dynamic_task.submit(
                        step=step,
                        user_id=user.id,
                        recipe_id=recipe.id if recipe else None,
                        execution_id=execution.id if execution else None,
                        stepwise_status=stepwise_status,
                        task_name=unique_task_id,
                        step_number=step_num,
                        db_used=db_used
                    )

                    futures.append(future)
                    step_to_future_map[step_num] = future

                # Wait for all futures to complete (blocking in sync mode)
                completed_futures = wait(futures)

                logger.info(
                    f"All {len(futures)} parallel tasks have completed")

                # Process results after all parallel executions complete
                for step_num, future in step_to_future_map.items():
                    try:
                        result = future.result()

                        if result["status"] == "interrupted":
                            status = "Interrupted"
                            stepwise_status.append({
                                "step": step_num,
                                "status": "interrupted",
                                "metainfo": {}
                            })
                        else:
                            stepwise_status.append({
                                "step": step_num,
                                "status": result["status"],
                                "metainfo": result["metainfo"]
                            })

                            if result["status"] == "success":
                                tokens_consumed += result["metainfo"].get(
                                    "total_tokens", 0)

                            if result["status"] == "failed":
                                logger.error(
                                    f"Step {step_num} failed: {result['metainfo']}")
                                raise Exception(result["metainfo"])

                    except Exception as e:
                        logger.error(
                            f"Error processing result for step {step_num}: {str(e)}")
                        if not isinstance(e, Exception):
                            e = Exception(str(e))
                        raise e

                    # Mark step as completed regardless of outcome
                    # to allow dependent steps to be evaluated
                    graph.mark_completed(step_num)

            # Update recipe if needed
            if recipe:
                recipe.save(using=db_used)

            # Update execution history
            if execution:
                # Ensure execution is refreshed from DB to include stepwise_op updates from workers
                try:
                    execution.refresh_from_db()
                except Exception:
                    execution = ExecutionHistory.objects.using(db_used).get(id=execution.id)

                # Pass the latest op (from DB) into the record so we don't overwrite it with stale memory
                self.handle_execution_history(
                    process="record",
                    execution=execution,
                    status=status,
                    stepwise_status=stepwise_status,
                    op=execution.stepwise_op,
                    db_used=db_used
                )

            # Update user access
            user_access.tokens_used += tokens_consumed
            user_access.executions_used += 1
            user_access.save(using=db_used)

            return {"success": True}

        except Exception as e:
            user = User.objects.using(db_used).get(id=user_id) if user_id else None
            recipe = Recipe.objects.using(db_used).get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.using(db_used).get(
                id=execution_id) if execution_id else None
            traceback_ = traceback.format_exc()
            self.logger.error(f"Workflow execution error: {e}\n{traceback_}")
            if recipe:
                recipe.save(using=db_used)
            user_access.tokens_used += tokens_consumed
            user_access.save(using=db_used)
            raise e


@flow(log_prints=True)
def execute_workflow(data: Dict[str, List], db_used: str,
                     recipe_id: Optional[int] = None,
                     user_id: Optional[int] = None,
                     execution_id: Optional[int] = None,
                     start_step=None, Priority=1) -> Dict[str, Any]:
    """
    Standalone version of execute_workflow that Prefect can find via entrypoint.
    This wrapper delegates to the class method.
    """
    logger = get_run_logger()

    logger.info(
        f"Starting standalone execute_workflow with recipe_id={recipe_id}, user_id={user_id}")

    # Create an instance of the engine
    engine = ParallelWorkflowEngine()

    # Call the class method
    def named_process_step(*args, **kwargs):
        return  engine.execute_workflow(*args, **kwargs)

    recipe = Recipe.objects.using(db_used).get(id=recipe_id)
    unique_recipe_id = f"{recipe.name}_{datetime.now()}"
    named_process_step.__name__ = f'{recipe.name}_{datetime.now().strftime("%d-%m-%Y %H:%M %p")}' if recipe else f"Recipe_{datetime.now().timestamp()}"
    dynamic_task = flow(flow_run_name=unique_recipe_id,log_prints=True)(named_process_step)

    # Call the class method
    return dynamic_task(
        data=data,
        recipe_id=recipe_id,
        user_id=user_id,
        execution_id=execution_id,
        start_step=start_step,
        Priority=Priority,
        db_used=db_used
    )


@flow(log_prints=True)
def Engine(data: Dict[str, List], db_used: str,
           recipe=None, user=None,
           execution=None, start_step=None, schedule=False, trigger=None):
    """
    Main entry point for workflow execution.
    This flow will be executed directly instead of using deployments.
    """
    from prefect.deployments import run_deployment

    logger = get_run_logger()
    # WORKER_QUEUE=WORK_POOL_NAME

    # ===== 1. PARAMETER SANITIZATION =====
    # Convert object IDs to integers to avoid serialization issues
    recipe_id = int(recipe.id) if hasattr(recipe, 'id') else (int(recipe) if recipe is not None else None)
    user_id = int(user.id) if hasattr(user, 'id') else (int(user) if user is not None else None)
    execution_id = int(execution.id) if execution and hasattr(execution, 'id') else (int(execution) if execution is not None else None)

    # Retrieve actual object for logging purposes
    try:
        if isinstance(user_id, int):
            user = User.objects.using(db_used).get(id=user_id)
        if isinstance(recipe_id, int):
            recipe = Recipe.objects.using(db_used).get(id=recipe_id)
        if isinstance(execution_id, int):
            execution = ExecutionHistory.objects.using(db_used).get(id=execution_id)
    except Exception as e:
        logger.error(f"Error retrieving object from IDs: {str(e)}")

    unique_id = f"{recipe.name if hasattr(recipe, 'name') else 'flow'}"
    logger.info(f"Starting Engine flow with ID: {unique_id}")
    logger.info(f"Tasks will be distributed to workers via queue: {WORK_POOL_NAME}")

    engine = ParallelWorkflowEngine()
    tag = os.getenv("FRONTEND_HOST", WORK_POOL_NAME)

    try:
        # ===== 2. PARAMETER PREPARATION =====
        # Log the actual types for debugging
        logger.info(
            f"Parameter types - recipe_id: {type(recipe_id)}, user_id: {type(user_id)}, execution_id: {type(execution_id)}")

       # Prepare serializable parameters
        serializable_params = {
            "data": data,
            "recipe_id": recipe_id,
            "user_id": user_id,
            "start_step": start_step,
            "db_used": db_used,
        }

        # Only include execution_id if it's not None
        if execution_id is not None:
            serializable_params["execution_id"] = execution_id

        try:
            json.dumps(serializable_params, default=str)
            logger.info("Parameters passed serialization test")
        except Exception as e:
            logger.error(f"Parameter serialization test failed: {e}")

        # ===== 3. DEPLOYMENT CREATION =====
        # Create a Server deployment for the workflow
        deployment = engine.execute_workflow.from_source(
            source='recipes',
            entrypoint="prefect_service.py:execute_workflow",
        )

        if schedule and trigger:
            rr_schedule = RRule(trigger, timezone='Asia/Kolkata')
            deployment_id = deployment.deploy(
                name=recipe.name,
                work_pool_name=WORK_POOL_NAME,
                parameters=serializable_params,
                tags=["scheduled"],
                build=False,
                ignore_warnings=True,
                schedule=rr_schedule,
            )
        else:
            deployment_id = deployment.deploy(
                name=unique_id,
                work_pool_name=WORK_POOL_NAME,
                parameters=serializable_params,
                tags=[f'{tag}', f'{datetime.now().strftime("%d-%m-%Y")}'],
                build=False,
                ignore_warnings=True,
            )

        # ===== 4. UPDATE DEPLOYMENT PATH =====

        # Run the async function to update the storage path
        success = asyncio.run(update_deployment_path(
            deployment_id, SERVER_WORK_DIR))

        # ===== 5. RUN DEPLOYMENT =====
        # Primary method - Run after successful path update
        if success and not schedule:
            logger.info(
                f"Storage path successfully updated to server path: {SERVER_WORK_DIR}")
            try:
                logger.info(f"Running deployment execute-workflow/{unique_id}")
                flow_run = run_deployment(
                    name=deployment_id,
                    parameters=serializable_params,
                    timeout=0  # Set to 0 for non-blocking behavior or a positive number of seconds to wait
                )
                logger.info(f"Started flow run with ID: {flow_run.id}")
            except Exception as e:
                logger.error(f"Failed to start flow run: {str(e)}")
        else:
            if not schedule:
                logger.warning(
                    f"Failed to update storage path. Flow may fail if paths don't match.")

                try:
                    import subprocess
                    import tempfile
                    import json

                    # Create a temporary JSON file with the update
                    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as temp:
                        json.dump({"pull_steps": [{"prefect.deployments.steps.set_working_directory": {
                            "directory": SERVER_WORK_DIR}}]}, temp)
                        temp_path = temp.name

                    # Call the CLI to update the deployment
                    cmd = ["prefect", "deployment", "update",
                           str(deployment_id), "--json", temp_path]
                    logger.info(f"Trying CLI update with command: {' '.join(cmd)}")
                    result = subprocess.run(cmd, capture_output=True, text=True)

                    if result.returncode == 0 and not deployment:
                        logger.info("Successfully updated path via CLI")
                        try:
                            logger.info(
                                f"Running deployment execute-workflow/{unique_id}")
                            flow_run = run_deployment(
                                name=deployment_id,
                                parameters=serializable_params,
                                timeout=0
                            )
                            logger.info(f"Started flow run with ID: {flow_run.id}")
                        except Exception as e:
                            logger.error(f"Failed to start flow run: {str(e)}")
                    else:
                        logger.error(f"CLI update failed: {result.stderr}")

                    # Clean up temporary file
                    os.unlink(temp_path)
                except Exception as e:
                    logger.error(f"Failed to update path via CLI: {str(e)}")

            logger.info(f"Deployment created with ID: {deployment_id}")
            logger.info(
                f"Automatically running deployment execute-workflow/{unique_id}")

        return {"success": True}

    except Exception as e:
        traceback_ = traceback.format_exc()
        logger.error(f"Flow {unique_id} failed: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "traceback": str(traceback_)
        }


async def update_deployment_path(deployment_id, new_path):
    logger = get_run_logger()

    try:
        print(f'Updating deployment path to {new_path}')
        # Initialize Prefect client
        async with get_client() as client:
            logger.info(
                f"Updating deployment {deployment_id} path to {new_path}")

            # Define the updated pull_steps
            updated_pull_steps = [
                {
                    "prefect.deployments.steps.set_working_directory": {
                        "directory": new_path
                    }
                }
            ]

            response = await client.request(
                "PATCH",
                "/deployments/{id}",
                path_params={"id": deployment_id},
                json={"pull_steps": updated_pull_steps},
            )

            logger.info(
                f"Successfully updated deployment path to {new_path}")
            logger.info(f"API response: {response}")

            return True
    except Exception as e:
        logger.error(f"Failed to update deployment path: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return False


def condition_propogation(workflow):
    pass
