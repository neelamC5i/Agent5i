import re
import copy
import traceback
import asyncio
import json
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Set, Tuple
from dataclasses import dataclass

# Prefect imports (used for parallel and sequential modes)
try:
    from prefect import flow, task, get_run_logger
    from prefect.futures import wait
    from prefect.deployments import run_deployment
    from prefect import get_client
    from prefect.schedules import RRule
    PREFECT_AVAILABLE = True
except ImportError:
    PREFECT_AVAILABLE = False
    # Create dummy decorators when Prefect is not available
    def flow(*args, **kwargs):
        def decorator(func):
            return func
        return decorator if args and callable(args[0]) else decorator
    
    def task(*args, **kwargs):
        def decorator(func):
            return func
        return decorator if args and callable(args[0]) else decorator
    
    def get_run_logger():
        return logging.getLogger("workflow_engine")

# Django imports
import django
import sys

# Ensure the Django settings module is set above the below dependencies
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.db.models import Sum, Count
import operator

# Application imports
from hub.main import main
from hub.schemas.agents_schemas import BaseInput
from config.settings import FRONTEND_HOST, WORK_POOL_NAME, SERVER_WORK_DIR


from hub.core.toolkit.tools.SendEmailTool import SendEmailTool
from administration.models import UserAccess, TokenUsage, Agent
from recipes.models import ExecutionHistory, ExecutionInterrupt
from recipes.models import Recipe

User = get_user_model()

OPERATORS = {
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne
}


@dataclass
class Step:
    step_number: int
    dependencies: Set[int]
    data: Dict[str, Any]


class DependencyGraph:
    """Handles dependencies between workflow steps for parallel execution"""
    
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


class UnifiedWorkflowEngine:
    """
    A workflow engine that can process steps in:
    1. parallel mode: using Prefect with dependency-based parallel execution
    2. sequential mode: using Prefect with sequential execution but distributed to workers
    3. basic mode: simple in-process execution without Prefect dependencies
    """
    
    def __init__(self, execution_mode="sequential"):
        """
        Initialize the workflow engine.
        
        Args:
            execution_mode: "parallel", "sequential", or "basic"
        """
        self.execution_mode = execution_mode
        self.logger = logging.getLogger(__name__)
        
        # Verify Prefect availability for parallel and sequential modes
        if not PREFECT_AVAILABLE and execution_mode in ["parallel", "sequential"]:
            self.logger.warning(f"Prefect not available, falling back to basic mode despite {execution_mode} mode requested")
            self.execution_mode = "basic"
    
    def send_secure_email(self, user, flow_id: int, exec_id: int) -> str:
        """Generate secure email link for workflow interrupts"""
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        secure_link = f"https://{FRONTEND_HOST}/recipe/inactive/flowhistory/{flow_id}/{exec_id}"
        return (
            f"Your input is needed to proceed with the recipe. Please click below:\n\n"
            f"{secure_link}\n\n"
            "Thank you for your prompt attention to this matter.\n\n"
        )

    def replace_output(self, ip: str, op: Dict[int, str], field_type: str) -> str:
        """Replace output placeholders with actual values"""
        if field_type == "json":
            op_index = int(ip.replace("#", ""))
            return op[op_index]

        ip_list = re.split(r"(#\d+)", ip)
        for index, ip_split in enumerate(ip_list):
            if "#" in ip_split:
                op_index = int(ip_split.replace("#", ""))
                ip_list[index] = op[op_index]
        return ''.join(ip_list)

    def handle_execution_history(self, process: str, **kwargs) -> Any:
        """Handle different execution history operations"""
        if process == "create":
            # Get recipe from ID if an ID was passed
            recipe_id = kwargs.get("recipe_id") or kwargs.get("recipe")
            if isinstance(recipe_id, int):
                recipe = Recipe.objects.get(id=recipe_id)
            else:
                recipe = kwargs["recipe"]

            return ExecutionHistory.objects.create(
                recipe=recipe,
                status='In Progress',
                error='',
                recipe_data=kwargs["data"]
            )

        if process == "record":
            # Get execution from ID if needed
            execution_id = kwargs.get("execution_id") or kwargs.get("execution")
            if isinstance(execution_id, int):
                execution = ExecutionHistory.objects.get(id=execution_id)
            else:
                execution = kwargs["execution"]

            execution.status = kwargs["status"]
            execution.completed_at = datetime.now()
            execution.stepwise_status = kwargs["stepwise_status"]
            execution.stepwise_op = kwargs["op"]

            try:
                token_queryset = TokenUsage.objects.filter(
                    execution_id=execution.id
                ).aggregate(total_tokens=Sum("token_count"))

                execution.tokens_used = token_queryset["total_tokens"] or 0
            except Exception as e:
                self.logger.error(f"Error calculating tokens: {e}")
                execution.tokens_used = 0

            execution.save()
            return True

        if process == "error":
            # Get execution from ID if needed
            execution_id = kwargs.get("execution_id") or kwargs.get("execution")
            if isinstance(execution_id, int):
                execution = ExecutionHistory.objects.get(id=execution_id)
            else:
                execution = kwargs["execution"]

            execution.status = kwargs["status"]
            execution.error = kwargs["error"]
            execution.traceback = kwargs["traceback_"]
            execution.completed_at = datetime.now()
            execution.stepwise_status = kwargs["stepwise_status"]
            execution.stepwise_op = kwargs["op"]
            execution.completed_at = datetime.now()

            try:
                token_queryset = TokenUsage.objects.filter(
                    execution_id=execution.id
                ).aggregate(total_tokens=Sum("token_count"))
                execution.tokens_used = token_queryset["total_tokens"] or 0
            except Exception as e:
                self.logger.error(f"Error calculating tokens: {e}")
                execution.tokens_used = 0

            execution.save()
            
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
    def process_step(self, step, op, user_id, recipe_id=None, execution_id=None, stepwise_status=None, task_name="unnamed", step_number=0):
        """Process a single workflow step - will be picked up by available workers when using Prefect"""
        try:
            # Get logger depending on the context
            if PREFECT_AVAILABLE and self.execution_mode in ["parallel", "sequential"]:
                logger = get_run_logger()
            else:
                logger = self.logger
                
            logger.info(f'Worker executing step {step_number} ({task_name}) at {datetime.now()}')
            
            # Handle step data depending on whether it's a Step object or direct dictionary
            if hasattr(step, 'data'):
                step_data = step.data
            else:
                step_data = step
                
            # Get model objects from IDs
            user = User.objects.get(id=user_id)
            recipe = Recipe.objects.get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.get(id=execution_id) if execution_id else None
            
            agent_name = step_data["name"]
            final_condition = True

            # Process conditions if they exist
            for condition in step_data.get("conditions", []):
                op_func = OPERATORS.get(condition["operator"])
                if not op_func:
                    logger.warning(f"Unknown operator: {condition['operator']}")
                    continue

                left_operand = condition["left_operand"]
                right_operand = condition["right_operand"]

                # Evaluate condition
                result = op_func(left_operand, right_operand)
                logger.info(f"Evaluating: {left_operand} {condition['operator']} {right_operand} → {result}")

                if not result:
                    logger.info(f"Step {step_data['step']} skipped due to condition failure.")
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

            # Process input parameters
            input_vars = []
            for input_param in step_data["input_params"]:
                ip = input_param.get("input")
                if not ip:
                    metadata[input_param["name"]] = ""
                elif "#" in ip:
                    result = self.replace_output(
                        ip, op, input_param["field_type"])
                    metadata[input_param["name"]] = result
                else:
                    input_vars.append(
                            {"name": input_param["name"], "input": ip})
                    metadata[input_param["name"]] = ip

            # Process user input
            user_ip = self.replace_output(
                step_data["user_input"], op, "text"
            ) if "#" in step_data["user_input"] else step_data["user_input"]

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
                    try:
                        agent = Agent.objects.get(name=agent_name)
                        token_usage_data = {
                            "user": user,
                            "agent": agent,
                            "cost": result["metainfo"]["total_cost"],
                            "token_count": result["metainfo"]["total_tokens"],
                            "status": True,
                        }
                        if recipe:
                            token_usage_data["recipe"] = recipe
                        if execution:
                            token_usage_data["execution"] = execution
                        TokenUsage.objects.create(**token_usage_data)
                    except Exception as e:
                        logger.error(f"Error tracking token usage: {str(e)}")

                return {
                    "step": step_data["step"],
                    "status": "success",
                    "metainfo": result["metainfo"],
                    "output": result["message"]
                }
            else:
                if step_data["type"] == "agents":
                    try:
                        agent = Agent.objects.get(name=agent_name)
                        TokenUsage.objects.create(
                            user=user, agent=agent, status=False
                        )
                    except Exception as e:
                        logger.error(f"Error tracking token usage: {str(e)}")
                        
                raise Exception(
                    f'{step_data["name"]} failed: {result["message"]}'
                )

        except Exception as e:
            # Get logger depending on the context
            if PREFECT_AVAILABLE and self.execution_mode in ["parallel", "sequential"]:
                logger = get_run_logger()
            else:
                logger = self.logger
                
            logger.error(f"Step processing error: {e}")
            traceback_ = traceback.format_exc()
            
            if stepwise_status is not None:
                stepwise_status.append({
                    "step": step_data["step"] if 'step_data' in locals() else 0,
                    "status": "failed",
                    "metainfo": str(e),
                })

            if 'execution_id' in locals() and execution_id:
                self.handle_execution_history(
                    process="error",
                    execution_id=execution_id,
                    status='Failed',
                    error=str(e),
                    traceback_=traceback_,
                    stepwise_status=stepwise_status if 'stepwise_status' in locals() else [],
                    op=op
                )

            error_result = {
                "step": step_data["step"] if 'step_data' in locals() else 0,
                "status": "failed",
                "metainfo": str(e),
                "output": None
            }
            
            # In sequential mode, reraise the exception to stop execution
            # In parallel mode, return the error to be handled by the workflow manager
            if self.execution_mode == "sequential":
                raise e
            else:
                return error_result

    def execute_workflow_basic(self, data: Dict[str, List],
                          recipe=None, user=None, execution=None, 
                          start_step=None, op={}):
        """
        Basic execution mode without Prefect dependencies, similar to the original WorkflowEngine
        """
        self.logger.info("Starting basic workflow execution")
        
        stepwise_status = []
        tokens_consumed = 0
        status = 'Completed'
        
        try:
            # Initialize execution if needed
            if recipe and not execution:
                execution = self.handle_execution_history(
                    process="create", recipe=recipe, data=data
                )
            elif execution:
                execution.status = "In Progress"
                execution.save()

            # Get user access
            user_access = UserAccess.objects.get(user=user) if user else None
            
            # Process each step sequentially
            for node in data["nodes"]:
                step_data = node["data"]
                step_num = step_data["step"]
                
                # Skip steps if needed
                if start_step and step_num < start_step:
                    stepwise_status.append({
                        "step": step_num, 
                        "status": "success", 
                        "metainfo": {}
                    })
                    continue
                
                # Process conditions if they exist
                final_condition = True
                for condition in step_data.get("conditions", []):
                    op_func = OPERATORS.get(condition["operator"])
                    if not op_func:
                        self.logger.warning(f"Unknown operator: {condition['operator']}")
                        continue
                        
                    left_operand = condition["left_operand"]
                    right_operand = condition["right_operand"]
                    
                    # Replace references in right_operand if needed
                    if isinstance(right_operand, str) and "#" in right_operand:
                        right_operand = self.replace_output(right_operand, op, "text")
                    
                    # Evaluate condition
                    result = op_func(left_operand, right_operand)
                    self.logger.info(f"Evaluating: {left_operand} {condition['operator']} {right_operand} → {result}")
                    
                    if not result:
                        self.logger.info(f"Step {step_num} skipped due to condition failure.")
                        final_condition = False
                        break
                
                if not final_condition:
                    stepwise_status.append({
                        "step": step_num,
                        "status": "skipped",
                        "metainfo": {"reason": "Condition not met"}
                    })
                    continue
                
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
                    
                    if execution:
                        ExecutionInterrupt.objects.update_or_create(
                            exec_history=execution,
                            defaults={'output': op}
                        )
                    
                    status = "Interrupted"
                    stepwise_status.append({
                        "step": step_num,
                        "status": "interrupted",
                        "metainfo": {}
                    })
                    break
                
                # Process the step (in basic mode, we call process_step directly)
                try:
                    result = self.process_step(
                        step=step_data,
                        op=op,
                        user_id=user.id,
                        recipe_id=recipe.id if recipe else None,
                        execution_id=execution.id if execution else None,
                        stepwise_status=stepwise_status,
                        task_name=step_data.get("name", "unnamed"),
                        step_number=step_num
                    )
                    
                    if result["status"] == "success":
                        op[step_num] = result["output"]
                        tokens_consumed += result["metainfo"].get("total_tokens", 0)
                        stepwise_status.append({
                            "step": step_num,
                            "status": "success",
                            "metainfo": result["metainfo"]
                        })
                    elif result["status"] == "skipped":
                        stepwise_status.append({
                            "step": step_num,
                            "status": "skipped",
                            "metainfo": result.get("metainfo", {})
                        })
                    elif result["status"] == "failed":
                        status = "Failed"
                        stepwise_status.append({
                            "step": step_num,
                            "status": "failed",
                            "metainfo": result.get("metainfo", {})
                        })
                        raise Exception(f"Step {step_num} failed: {result.get('metainfo', 'Unknown error')}")
                    
                except Exception as e:
                    self.logger.error(f"Error in basic step {step_num}: {str(e)}")
                    status = "Failed"
                    traceback_ = traceback.format_exc()
                    
                    stepwise_status.append({
                        "step": step_num,
                        "status": "failed",
                        "metainfo": str(e)
                    })
                    
                    if execution:
                        self.handle_execution_history(
                            process="error",
                            execution=execution,
                            status="Failed",
                            error=str(e),
                            traceback_=traceback_,
                            stepwise_status=stepwise_status,
                            op=op
                        )
                        
                    if recipe:
                        link = self.send_secure_email(
                            user, flow_id=recipe.id, exec_id=execution.id)
                        email_tool = SendEmailTool()
                        email_tool._run(
                            subject=f'Recipe {recipe.name} has encountered an error!',
                            body=link,
                            to_email=user.email
                        )
                    
                    raise e
            
            # Update recipe if needed
            if recipe:
                recipe.save()
            
            # Update execution history
            if execution:
                self.handle_execution_history(
                    process="record",
                    execution=execution,
                    status=status,
                    stepwise_status=stepwise_status,
                    op=op
                )
            
            # Update user access
            if user_access:
                user_access.tokens_used += tokens_consumed
                user_access.executions_used += 1
                user_access.save()
                
            return {"success": True, "result": op}
            
        except Exception as e:
            self.logger.error(f"Basic workflow execution error: {str(e)}")
            traceback_ = traceback.format_exc()
            
            # Update user access if possible
            if 'user_access' in locals() and user_access:
                user_access.tokens_used += tokens_consumed
                user_access.save()
            
            return {"success": False, "result": op, "error": str(e), "traceback": traceback_}

    @flow(log_prints=True)
    def execute_workflow_prefect(self, data: Dict[str, List],
                         recipe_id: Optional[int] = None, user_id: Optional[int] = None,
                         execution_id: Optional[int] = None, start_step=None, op={}, 
                         Priority=1, execution_mode=None) -> Dict[str, Any]:
        """
        Execute workflow with either parallel or sequential processing using Prefect
        """
        from prefect import get_run_logger

        logger = get_run_logger()
        logger.info(f"Starting workflow execution with mode: {execution_mode or self.execution_mode}")
        
        # Use specified execution mode if provided, otherwise use the instance's mode
        mode = execution_mode or self.execution_mode
        
        stepwise_status = []
        tokens_consumed = 0
        status = 'Completed'

        try:
            # Get model objects from IDs
            user = User.objects.get(id=user_id) if user_id else None
            recipe = Recipe.objects.get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.get(
                id=execution_id) if execution_id else None

            # Initialize execution if needed
            if recipe and not execution:
                execution = self.handle_execution_history(
                    process="create", recipe=recipe, data=data
                )
            elif execution:
                execution.status = "In Progress"
                execution.save()

            # Get user access
            user_access = UserAccess.objects.get(user=user) if user else None

            # Process start step if specified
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
                
            #----- PARALLEL EXECUTION MODE -----
            if mode == "parallel":
                logger.info("Executing workflow in parallel mode")
                
                # Build dependency graph for parallel execution
                graph = self.build_dependency_graph(data)
                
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

                    logger.info(f"Submitting {len(ready_steps)} tasks for parallel execution")

                    for step in ready_steps:
                        step_num = step.step_number
                        task_name = step.data["name"]

                        # Create a unique task name for this run
                        unique_task_id = f"{task_name}_{step_num}_{datetime.now().timestamp()}"

                        def named_process_step(*args, **kwargs):
                            return self.process_step(*args, **kwargs)
                        
                        named_process_step.__name__ = f"{recipe.name}_{task_name}_{datetime.now().timestamp()}" if recipe else f"process_{task_name}_{datetime.now().timestamp()}"
                        dynamic_task = task(task_run_name=unique_task_id, log_prints=True)(named_process_step)

                        # Submit the task to be picked up by a worker
                        future = dynamic_task.submit(
                            step=step,
                            op=op,
                            user_id=user.id if user else None,
                            recipe_id=recipe.id if recipe else None,
                            execution_id=execution.id if execution else None,
                            stepwise_status=stepwise_status,
                            task_name=unique_task_id,
                            step_number=step_num,
                        )

                        futures.append(future)
                        step_to_future_map[step_num] = future

                    # Wait for all futures to complete (blocking in sync mode)
                    completed_futures = wait(futures)

                    logger.info(f"All {len(futures)} parallel tasks have completed")

                    # Process results after all parallel executions complete
                    for step_num, future in step_to_future_map.items():
                        try:
                            result = future.result()

                            if not result:
                                # If the result is None, the step has failed
                                logger.error(f"Step {step_num} returned None result")
                                continue

                            if result["status"] == "interrupted":
                                status = "Interrupted"
                                stepwise_status.append({
                                    "step": step_num,
                                    "status": "interrupted",
                                    "metainfo": {}
                                })
                                
                                if execution:
                                    ExecutionInterrupt.objects.update_or_create(
                                        exec_history=execution,
                                        defaults={'output': op}
                                    )
                                    
                                break
                            else:
                                stepwise_status.append({
                                    "step": step_num,
                                    "status": result["status"],
                                    "metainfo": result.get("metainfo", {})
                                })

                                if result.get("output") is not None:
                                    op[step_num] = result["output"]

                                if result["status"] == "success":
                                    if "metainfo" in result and "total_tokens" in result["metainfo"]:
                                        tokens_consumed += result["metainfo"]["total_tokens"]

                                if result["status"] == "failed":
                                    logger.error(f"Step {step_num} failed: {result['metainfo']}")
                                    status = "Failed"
                                    raise Exception(f"Step {step_num} failed: {result.get('metainfo', 'Unknown error')}")

                        except Exception as e:
                            logger.error(f"Error processing result for step {step_num}: {str(e)}")
                            status = "Failed"
                            raise e

                        # Mark step as completed regardless of outcome
                        # to allow dependent steps to be evaluated
                        graph.mark_completed(step_num)
                
                # If interrupted or failed, break out of the loop
                if status == "Interrupted" or status == "Failed":
                    pass

            #----- SEQUENTIAL EXECUTION MODE -----
            else:
                logger.info("Executing workflow in sequential mode")
                
                # Process each step sequentially
                for step_node in data["nodes"]:
                    step_data = step_node["data"]
                    step_num = step_data["step"]
                    
                    # Skip steps if needed (already handled by the start_step filtering)
                    if start_step and step_num < start_step:
                        continue
                    
                    # Create a unique task name for this step
                    task_name = f"{step_data.get('name', 'step')}_{step_num}_{datetime.now().timestamp()}"
                    
                    def named_process_step(*args, **kwargs):
                        return self.process_step(*args, **kwargs)
                    
                    named_process_step.__name__ = f"{recipe.name}_{task_name}_{datetime.now().timestamp()}" if recipe else f"process_{task_name}_{datetime.now().timestamp()}"
                    dynamic_task = task(task_run_name=task_name, log_prints=True)(named_process_step)
                    
                    # Process the step
                    try:
                        result = dynamic_task.submit(
                            step=step_data,
                            op=op,
                            user_id=user.id if user else None,
                            recipe_id=recipe.id if recipe else None,
                            execution_id=execution.id if execution else None,
                            stepwise_status=stepwise_status,
                            task_name=task_name,
                            step_number=step_num
                        ).result()
                        
                        # Handle the result
                        if result["status"] == "interrupted":
                            status = "Interrupted"
                            stepwise_status.append({
                                "step": step_num,
                                "status": "interrupted",
                                "metainfo": {}
                            })
                            
                            if execution:
                                ExecutionInterrupt.objects.update_or_create(
                                    exec_history=execution,
                                    defaults={'output': op}
                                )
                            
                            break
                        
                        elif result["status"] == "success":
                            stepwise_status.append({
                                "step": step_num,
                                "status": "success",
                                "metainfo": result.get("metainfo", {})
                            })
                            
                            op[step_num] = result["output"]
                            
                            if "metainfo" in result and "total_tokens" in result["metainfo"]:
                                tokens_consumed += result["metainfo"]["total_tokens"]
                        
                        elif result["status"] == "skipped":
                            stepwise_status.append({
                                "step": step_num,
                                "status": "skipped",
                                "metainfo": result.get("metainfo", {})
                            })
                            
                        elif result["status"] == "failed":
                            status = "Failed"
                            stepwise_status.append({
                                "step": step_num,
                                "status": "failed",
                                "metainfo": result.get("metainfo", {})
                            })
                            raise Exception(f"Step {step_num} failed: {result.get('metainfo', 'Unknown error')}")
                            
                    except Exception as e:
                        logger.error(f"Error in sequential step {step_num}: {str(e)}")
                        status = "Failed"
                        raise e

            # Update recipe if needed
            if recipe:
                recipe.save()

            # Update execution history
            if execution:
                self.handle_execution_history(
                    process="record",
                    execution=execution,
                    status=status,
                    stepwise_status=stepwise_status,
                    op=op
                )

            # Update user access
            if user_access:
                user_access.tokens_used += tokens_consumed
                user_access.executions_used += 1
                user_access.save()

            return {"success": True, "result": op}

        except Exception as e:
            user = User.objects.get(id=user_id) if user_id else None
            recipe = Recipe.objects.get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.get(
                id=execution_id) if execution_id else None
            traceback_ = traceback.format_exc()
            logger.error(f"Workflow execution error: {e}\n{traceback_}")
            
            if recipe:
                recipe.save()
                
            if user_access:
                user_access.tokens_used += tokens_consumed
                user_access.save()
                
            if execution:
                self.handle_execution_history(
                    process="error",
                    execution=execution,
                    status='Failed',
                    error=str(e),
                    traceback_=traceback_,
                    stepwise_status=stepwise_status,
                    op=op
                )
            
            return {"success": False, "result": op, "error": str(e), "traceback": traceback_}
    
@flow(log_prints=True)
def execute_workflow_unified(data: Dict[str, List],
                         recipe_id=None, user_id=None, recipe=None, user=None,
                         execution_id=None, execution=None, start_step=None, op={}, 
                         Priority=1, execution_mode=None) -> Dict[str, Any]:
        """
        Main entry point for workflow execution in any mode
        """
        # Resolve mode - use specified mode or fallback to instance mode
        mode = execution_mode 
        
        # Convert objects to IDs if needed
        if recipe and not recipe_id:
            recipe_id = recipe.id
        if user and not user_id:
            user_id = user.id
        if execution and not execution_id:
            execution_id = execution.id

        engine= UnifiedWorkflowEngine(execution_mode=mode)
            
        # For basic mode, use the simplified execution path
        if mode == "basic" or not PREFECT_AVAILABLE:
            # Get objects from IDs if needed
            recipe_obj = Recipe.objects.get(id=recipe_id) if recipe_id and not recipe else recipe
            user_obj = User.objects.get(id=user_id) if user_id and not user else user
            execution_obj = ExecutionHistory.objects.get(id=execution_id) if execution_id and not execution else execution
            
            return engine.execute_workflow_basic(
                data=data,
                recipe=recipe_obj,
                user=user_obj,
                execution=execution_obj,
                start_step=start_step,
                op=op
            )
        # For Prefect-based modes, use the Prefect workflow
        else:
            return engine.execute_workflow_prefect(
                data=data,
                recipe_id=recipe_id,
                user_id=user_id,
                execution_id=execution_id,
                start_step=start_step,
                op=op,
                Priority=Priority,
                execution_mode=mode
            )


def execute_workflow(data: Dict[str, List],
                     recipe_id=None, user_id=None, recipe=None, user=None,
                     execution_id=None, execution=None, start_step=None, op={}, 
                     Priority=1, execution_mode="sequential") -> Dict[str, Any]:
    """
    Standalone function that creates an engine instance and executes the workflow
    """
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("workflow_engine")
    
    # Create an instance of the engine with the specified execution mode
    engine = UnifiedWorkflowEngine(execution_mode=execution_mode)
    
    # Log start of execution
    logger.info(f"Starting standalone execute_workflow with mode={execution_mode}")
    
    # Execute the workflow using the engine
    return engine.execute_workflow_basic(
        data=data,
        recipe_id=recipe_id,
        user_id=user_id,
        recipe=recipe,
        user=user,
        execution_id=execution_id,
        execution=execution,
        start_step=start_step,
        op=op,
        Priority=Priority,
        execution_mode=execution_mode
    )


# If prefect is available, create flow and engine functions

@flow(log_prints=True)
def engine(data: Dict[str, List],
            recipe=None, user=None,
            execution=None, start_step=None, op={},
            schedule=False, trigger=None,
            execution_mode="sequential"):
    """
    Main entry point for workflow execution when using Prefect.
    Creates a deployment for the workflow and runs it.
    """
    from prefect.deployments import run_deployment

    print(f'Inside Prefect Engine with execution mode: {execution_mode}')

    logger = get_run_logger()
    logger.info(f"Starting Engine flow with execution mode: {execution_mode}")

    # ===== 1. PARAMETER SANITIZATION =====
    # Convert object IDs to integers to avoid serialization issues
    recipe_id = int(recipe.id) if hasattr(recipe, 'id') else (int(recipe) if recipe is not None else None)
    user_id = int(user.id) if hasattr(user, 'id') else (int(user) if user is not None else None)
    execution_id = int(execution.id) if execution and hasattr(execution, 'id') else (int(execution) if execution is not None else None)

    # Retrieve actual objects for logging purposes
    try:
        if isinstance(user_id, int):
            user = User.objects.get(id=user_id)
        if isinstance(recipe_id, int):
            recipe = Recipe.objects.get(id=recipe_id)
        if isinstance(execution_id, int):
            execution = ExecutionHistory.objects.get(id=execution_id)
    except Exception as e:
        logger.error(f"Error retrieving objects from IDs: {str(e)}")

    unique_id = f"{recipe.name if hasattr(recipe, 'name') else 'flow'}"
    logger.info(f"Starting Engine flow with ID: {unique_id}")
    logger.info(f"Tasks will be distributed to workers via queue: {WORK_POOL_NAME}")

    engine = UnifiedWorkflowEngine(execution_mode=execution_mode)
    tag = os.getenv("FRONTEND_HOST", f"{execution_mode}-agent-flows")

    try:
        # ===== 2. PARAMETER PREPARATION =====
        logger.info(
            f"Parameter types - recipe_id: {type(recipe_id)}, user_id: {type(user_id)}, execution_id: {type(execution_id)}")

        # Prepare serializable parameters
        serializable_params = {
            "data": data,
            "recipe_id": recipe_id,
            "user_id": user_id,
            "start_step": start_step,
            "op": op,
            "execution_mode": execution_mode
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
        entrypoint = "unified_workflow_basic.py:execute_workflow_unified"

        deployment = engine.execute_workflow_prefect.from_source(
            source='recipes',
            entrypoint=entrypoint,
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
                tags=[f'{tag}',f'{datetime.now().strftime("%d-%m-%Y")}'],
                build=False,
                ignore_warnings=True
            )
        
        # ===== 4. UPDATE DEPLOYMENT PATH =====
        success = asyncio.run(update_deployment_path(
            deployment_id, SERVER_WORK_DIR))
        
        # ===== 5. RUN DEPLOYMENT =====
        if success and not schedule:
            logger.info(
                f"Storage path successfully updated to server path: {SERVER_WORK_DIR}")
            try:
                logger.info(f"Running deployment execute-workflow/{unique_id}")
                flow_run = run_deployment(
                    name=deployment_id,
                    parameters=serializable_params,
                    timeout=0  # Set to 0 for non-blocking behavior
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

                    if result.returncode == 0 and not schedule:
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

        return {"success": True, "result": op}

    except Exception as e:
        traceback_ = traceback.format_exc()
        logger.error(f"Flow {unique_id} failed: {str(e)}")
        return {
            "success": False,
            "result": op,
            "error": str(e),
            "traceback": str(traceback_)
        }



async def update_deployment_path(deployment_id, new_path):
    """Update the deployment path to point to the server directory"""
    if not PREFECT_AVAILABLE:
        return False
        
    try:
        logger = get_run_logger()
        logger.info(f'Updating deployment path to {new_path}')
        
        # Initialize Prefect client
        async with get_client() as client:
            logger.info(f"Updating deployment {deployment_id} path to {new_path}")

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

            logger.info(f"Successfully updated deployment path to {new_path}")
            logger.info(f"API response: {response}")

            return True
    except Exception as e:
        logging.error(f"Failed to update deployment path: {str(e)}")
        logging.error(traceback.format_exc())
        return False


def condition_propogation(workflow):
    """Placeholder for future implementation of condition propagation"""
    pass