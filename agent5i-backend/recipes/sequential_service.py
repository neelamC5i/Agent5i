import re
import copy
import traceback
import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Dict, Any, List, Optional, Set

# Prefect imports
from prefect import flow, task, get_run_logger
from prefect.futures import wait
from prefect.deployments import run_deployment
from prefect import get_client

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
from django.db.models import Sum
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

class WorkflowEngine:
    """
    A workflow engine that processes steps sequentially but distributes 
    the execution of individual steps to Prefect workers.
    """

    def __init__(self):
        self.logger = get_run_logger()
    
    @task
    def send_secure_email(self, user, flow_id, exec_id):
        """Generate secure email link for workflow interrupts"""
        # Generate token & encoded user ID
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        secure_link = f"https://{FRONTEND_HOST}/recipe/inactive/flowhistory/{flow_id}/{exec_id}"
        message = (
            f"Your input is needed to proceed with the recipe. Kindly click the link below to provide the required details:\n\n"
            f"{secure_link}\n\n"
            "Thank you for your prompt attention to this matter.\n\n"
        )
        return message

    @task
    def replace_output(self, ip, op, _type):
        """Replace output placeholders with actual values"""
        if _type == "json":
            op_index = int(ip.replace("#", ""))
            return op[op_index]

        ip_list = re.split(r"(#\d+)", ip)
        for index, ip_split in enumerate(ip_list):
            if "#" in ip_split:
                op_index = int(ip_split.replace("#", ""))
                ip_list[index] = op[op_index]
        ip = ''.join(ip_list)
        return ip

    @task
    def handle_execution_history(self, process, **kwargs):
        """Handle different execution history operations"""
        if process == "create":
            execution = ExecutionHistory.objects.create(
                recipe=kwargs["recipe"],
                status='In Progress',
                error='',
                recipe_data=kwargs["data"]
            )
            return execution
        
        if process == "record":
            execution = kwargs["execution"]
            execution.status = kwargs["status"]
            execution.completed_at = datetime.now()
            execution.stepwise_status = kwargs["stepwise_status"]
            execution.stepwise_op = kwargs["op"]
            try:
                execution.tokens_used = TokenUsage.objects.filter(execution_id=execution.id).aggregate(
                    total_tokens=Sum("token_count"))["total_tokens"] or 0
            except Exception as e:
                execution.tokens_used = 0
            execution.save()
            return True
        
        if process == "error":
            execution = kwargs["execution"]
            execution.status = kwargs["status"]
            execution.error = kwargs["error"]
            execution.traceback = kwargs["traceback_"]
            execution.completed_at = datetime.now()
            execution.stepwise_status = kwargs["stepwise_status"]
            execution.stepwise_op = kwargs["op"]
            try:
                execution.tokens_used = TokenUsage.objects.filter(execution_id=execution.id).aggregate(
                    total_tokens=Sum("token_count"))["total_tokens"] or 0
            except Exception as e:
                execution.tokens_used = 0
            execution.save()
            return execution

    @task
    def process_step(self, step, op, user_id, recipe_id=None, execution_id=None, stepwise_status=None, step_number=0):
        """
        Process a single workflow step - will be distributed to workers
        """
        logger = get_run_logger()
        logger.info(f"Worker executing step {step_number} ({step.get('name', 'unnamed')}) at {datetime.now()}")
        
        try:
            user = User.objects.get(id=user_id)
            recipe = Recipe.objects.get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.get(
                id=execution_id) if execution_id else None
            # ------------- CONDITIONS IN RECIPE -------------
            final_condition = True
            if "conditions" in step:
                for condition in step["conditions"]:
                    op_func = OPERATORS.get(condition["operator"])
                    result = op_func(
                        condition["left_operand"], condition["right_operand"])
                    if result is False:
                        logger.info(
                            f'Step {step["step"]} has been stopped since the following condition did not match: {condition["left_operand"]} {condition["operator"]} {condition["right_operand"]}')
                        final_condition = False
                        break
                        
            if final_condition is False:
                return {
                    "step": step["step"],
                    "status": "skipped",
                    "metainfo": {"reason": "Condition not met"}
                }

            # ------------- CHECK USER INTERRUPT -------------
            if "interrupt" in step and step["interrupt"] is True:
                # Create this as a separate task that returns a link
                link = self.send_secure_email(
                    user, flow_id=recipe.id, exec_id=execution.id)
                
                email_tool = SendEmailTool()
                email_tool._run(
                    subject=f'Input Required for {recipe.name}',
                    body=link,
                    to_email=user.email
                )
                
                return {
                    "step": step["step"],
                    "status": "interrupted",
                    "metainfo": {}
                }

            # ------------- METADATA CREATION -------------
            metadata = {"mode": "single", "chat_history": []}
            agent_name = step["name"]
            input_vars = []

            if "rules" in step:
                metadata["rules"] = step["rules"]
            if "outputType" in step:
                metadata["outputType"] = step["outputType"]
            if "tools" in step:
                metadata["tools"] = step["tools"]

            # ------------- USER INPUT MANIPULATION -------------
            for input_param in step["input_params"]:
                if "input" in input_param:
                    ip = str(input_param["input"])
                else:
                    input_param["input"] = None
                    ip = ""
                
                if ip:
                    if "#" in ip:
                        ip = self.replace_output(ip, op, input_param["field_type"])
                    input_vars.append(
                        {"name": input_param["name"], "input": ip})
                    metadata[input_param["name"]] = ip

            if "#" in step["user_input"]:
                user_ip = self.replace_output(step["user_input"], op, "text")
            else:
                user_ip = step["user_input"]

            # ------------- CUSTOM AGENT -------------
            custom_name = None
            if "agent_type" in step:
                if step["agent_type"] == "custom" or step["agent_type"] == "custom-agent":
                    custom_name = "SkeletonGraphAgent"
                    metadata["agent_name"] = step.get("agent_name") or step.get("name")
                    metadata["system_prompt"] = step["system_prompt"]
                    metadata["input_variables"] = input_vars
                    print(f"Input variables: {input_vars}")
                    metadata["use_mcp_tools"] = step.get("use_mcp_tools", False)
                    metadata["mcp_tools"] = step.get("mcp_tools", [])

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
                elif step["agent_type"] == "custom-supervisor":
                    custom_name = "SupervisorGraphAgent"
                    # Get supervisor agent configuration from step
                    supervisor_config = step.get("supervisor_config", {})
                    workers_config = step.get("workers_config", [])
                    max_iterations = int(step.get("max_iterations", 10))
                    logging_config = step.get("logging_config", {})

                    # Parse input_variables if present
                    input_variables = step.get("input_variables", [])
                    if isinstance(input_variables, str):
                        input_variables = json.loads(input_variables)

                    # Build metadata for SupervisorGraphAgent
                    supervisor_metadata = {
                        "mode": "single",
                        "supervisor": supervisor_config,
                        "workers": workers_config,
                        "max_iterations": max_iterations,
                        "logging_config": logging_config,
                        "user_id": user_id,
                        "chat_history": metadata.get("chat_history", []),
                        "input_variables": input_variables,
                        "use_mcp_tools": step.get("use_mcp_tools", False)
                    }
                    metadata = supervisor_metadata
                elif step["agent_type"] == "custom-sequential":
                    custom_name = "SequentialGraphAgent"
                    # Get sequential agent configuration from step
                    nodes_config = step.get("nodes_config", [])
                    logging_config = step.get("logging_config", {})

                    # Parse input_variables if present
                    input_variables = step.get("input_variables", [])
                    if isinstance(input_variables, str):
                        input_variables = json.loads(input_variables)

                    # Build metadata for SequentialGraphAgent
                    sequential_metadata = {
                        "mode": "single",
                        "nodes": nodes_config,
                        "logging_config": logging_config,
                        "user_id": user_id,
                        "chat_history": metadata.get("chat_history", []),
                        "input_variables": input_variables,
                        "use_mcp_tools": step.get("use_mcp_tools", False)
                    }
                    metadata = sequential_metadata

            if custom_name:
                agent_name = custom_name

            # ------------- EXECUTE -------------
            input_payload = BaseInput(
                sender="1f23a2b7-97e3-4cfe-b6e0-1f0af3ca2d51",
                type=step["type"],
                name=agent_name,
                user_input=user_ip,
                metadata=metadata
            )
            
            result = main(input_payload)

            # ------------- HANDLE RESULTS -------------
            if result["success"]:
                # Token Usage Capture
                if step["type"] == "agents":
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
                    "step": step["step"],
                    "status": "success",
                    "metainfo": result["metainfo"],
                    "output": result["message"]
                }
            else:
                if step["type"] == "agents":
                    try:
                        agent = Agent.objects.get(name=agent_name)
                        TokenUsage.objects.create(
                            user=user, agent=agent, status=False)
                    except Exception as e:
                        logger.error(f"Error tracking token usage: {str(e)}")
                
                error_msg = f'{agent_name} did not run successfully due to {result["message"]}'
                raise Exception(error_msg)
                
        except Exception as e:
            logger.error(f"Step processing error: {str(e)}")
            traceback_ = traceback.format_exc()
            
            return {
                "step": step["step"],
                "status": "failed",
                "metainfo": str(e),
                "traceback": traceback_
            }

    @flow(log_prints=True)
    def execute_workflow_flow(self, data, recipe_id=None, user_id=None, execution_id=None, start_step=None, op={}):
        """
        Main flow that executes the workflow by sending steps to workers
        """
        logger = get_run_logger()
        logger.info(f"Starting workflow execution at {datetime.now()}")
        
        stepwise_status = []
        tokens_consumed = 0
        status = 'Completed'
        user_access = None
        
        try:
            # Get model objects from IDs
            user = User.objects.get(id=user_id) if user_id else None
            recipe = Recipe.objects.get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.get(
                id=execution_id) if execution_id else None

            # Initialize execution if needed
            if recipe and not execution:
                execution = self.handle_execution_history(
                    process="create", recipe=recipe, data=data)
            elif execution:
                execution.status = "In Progress"
                execution.save()

            # Get user access
            if user:
                user_access = UserAccess.objects.get(user=user)
            
            # Process each step in sequence
            for step_node in data["nodes"]:
                step = step_node["data"]
                
                # Skip steps if specified
                if start_step and step["step"] < start_step:
                    stepwise_status.append(
                        {"step": step["step"], "status": "success", "metainfo": {}})
                    continue
                
                # Create a unique task name for this step
                task_name = f"{step.get('name', 'step')}_{step['step']}_{datetime.now().timestamp()}"
                def named_process_step(*args, **kwargs):
                        print(f"Executing task: {task_name}")
                        return  self.process_step(*args, **kwargs)
                    
                named_process_step.__name__ = f"{recipe.name}_{task_name}_{datetime.now().timestamp()}" if recipe else f"process_{task_name}_{datetime.now().timestamp()}"
                dynamic_task = task(task_run_name=task_name,log_prints=True)(named_process_step)
                
                # Process the step using our task
                future = dynamic_task.submit(
                    step=step,
                    op=op,
                    user_id=user_id,
                    recipe_id=recipe_id,
                    execution_id=execution.id if execution else None,
                    stepwise_status=stepwise_status,
                    step_number=step["step"]
                )
                
                # Wait for this step to complete before proceeding to the next
                # This maintains sequential execution while distributing the work
                result = future.result()
                
                # Handle the result of this step
                if result["status"] == "interrupted":
                    status = "Interrupted"
                    stepwise_status.append({
                        "step": step["step"],
                        "status": "interrupted",
                        "metainfo": {}
                    })
                    
                    # Create interrupt record
                    ExecutionInterrupt.objects.update_or_create(
                        exec_history=execution,
                        defaults={'output': op}
                    )
                    
                    # We break the loop on interrupt
                    break
                    
                elif result["status"] == "success":
                    stepwise_status.append({
                        "step": step["step"],
                        "status": "success",
                        "metainfo": result["metainfo"]
                    })
                    
                    # Store the output
                    op[step["step"]] = result["output"]
                    
                    # Track tokens
                    if "metainfo" in result and "total_tokens" in result["metainfo"]:
                        tokens_consumed += result["metainfo"]["total_tokens"]
                        
                elif result["status"] == "failed":
                    # For failed steps, we add to status and then break the loop
                    stepwise_status.append({
                        "step": step["step"],
                        "status": "failed",
                        "metainfo": result.get("metainfo", {})
                    })
                    
                    status = "Failed"
                    raise Exception(result.get("metainfo", "Step execution failed"))
                    
                elif result["status"] == "skipped":
                    # For skipped steps, we continue to the next one
                    stepwise_status.append({
                        "step": step["step"],
                        "status": "skipped",
                        "metainfo": result.get("metainfo", {})
                    })
            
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
            logger.error(f"Workflow execution error: {str(e)}")
            traceback_ = traceback.format_exc()
            
            if recipe:
                recipe.save()
                
                # Send error notification
                try:
                    link = self.send_secure_email(
                        user, flow_id=recipe.id, exec_id=execution.id if execution else None)
                    
                    email_tool = SendEmailTool()
                    email_tool._run(
                        subject=f'Recipe {recipe.name} has encountered an error!',
                        body=link,
                        to_email=user.email
                    )
                except Exception as email_error:
                    logger.error(f"Error sending notification email: {str(email_error)}")
            
            # Update execution history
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
            
            # Update user token usage
            if user_access:
                user_access.tokens_used += tokens_consumed
                user_access.save()
            
            return {"success": False, "result": op, "error": str(e), "traceback": traceback_}

# Convenience function to create an instance and run the workflow
@flow(log_prints=True)
def execute_workflow_flow(data: Dict[str, List],
                     recipe_id: Optional[int] = None,
                     user_id: Optional[int] = None,
                     execution_id: Optional[int] = None,
                     start_step=None, op={}, Priority=1):
    """
    Standalone version that can be called directly or via entry point.
    """
    logger = get_run_logger()
    logger.info(
        f"Starting standalone Sequential execute_workflow with recipe_id={recipe_id}, user_id={user_id}")
    
    engine = WorkflowEngine()
    def named_process_step(*args, **kwargs):
        return  engine.execute_workflow_flow(*args, **kwargs)

    recipe = Recipe.objects.get(id=recipe_id)
    unique_recipe_id = f'{recipe.name}_{datetime.now().strftime("%d-%m-%Y")}'
    named_process_step.__name__ = f'{recipe.name}_{datetime.now().strftime("%d-%m-%Y %H:%M %p")}' if recipe else f"Recipe_{datetime.now().timestamp()}"
    dynamic_task = flow(flow_run_name=unique_recipe_id,log_prints=True)(named_process_step)

    # Call the class method
    return dynamic_task(
        data=data,
        recipe_id=recipe_id,
        user_id=user_id,
        execution_id=execution_id,
        start_step=start_step,
        op=op,
    )

@flow(log_prints=True)
def sequential_engine(data: Dict[str, List],
           recipe=None, user=None,
           execution=None, start_step=None, op={}, schedule=False, trigger=None):
        """
        Main entry point for workflow execution.
        This creates a deployment for execute_workflow_flow and runs it.
        """
        from prefect.deployments import run_deployment
        from prefect.schedules import RRule
        
        logger = get_run_logger()
        
        # ===== 1. PARAMETER SANITIZATION =====
        # Convert object IDs to integers to avoid serialization issues
        recipe_id = int(recipe.id) if hasattr(recipe, 'id') else (int(recipe) if recipe is not None else None)
        user_id = int(user.id) if hasattr(user, 'id') else (int(user) if user is not None else None)
        execution_id = int(execution.id) if execution and hasattr(execution, 'id') else (int(execution) if execution is not None else None)
        
        # Log for debugging
        logger.info(f"Parameter types - recipe_id: {type(recipe_id)}, user_id: {type(user_id)}, execution_id: {type(execution_id)}")
        
        # Generate a unique ID for this run
        from recipes.models import Recipe
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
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
        
        engine = WorkflowEngine()

        tag = os.getenv("FRONTEND_HOST", "sequential-agent-flows")

        
        try:
            # ===== 2. PREPARE PARAMETERS FOR SERIALIZATION =====
            serializable_params = {
                "data": data,
                "recipe_id": recipe_id,
                "user_id": user_id,
                "start_step": start_step,
                "op": op
            }
            
            # Only include execution_id if it's not None
            if execution_id is not None:
                serializable_params["execution_id"] = execution_id
                
            # Test serialization
            try:
                json.dumps(serializable_params, default=str)
                logger.info("Parameters passed serialization test")
            except Exception as e:
                logger.error(f"Parameter serialization test failed: {e}")
                
            # ===== 3. CREATE DEPLOYMENT =====
            def named_process_step(*args, **kwargs):
                return  engine.execute_workflow_flow(*args, **kwargs)

            unique_recipe_id = f"{recipe.name}_{datetime.now()}"
            named_process_step.__name__ = f"{recipe.name}_{datetime.now().timestamp()}" if recipe else f"Recipe_{datetime.now().timestamp()}"
            dynamic_task = flow(flow_run_name=unique_recipe_id,log_prints=True)(named_process_step)

            deployment = dynamic_task.from_source(
                source='recipes',
                entrypoint="sequential_service.py:execute_workflow_flow",
            )
            
            # Create deployment with or without schedule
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
                logger.info(f"Storage path successfully updated to server path: {SERVER_WORK_DIR}")
                try:
                    logger.info(f"Running deployment execute-workflow-flow/{unique_id}")
                    flow_run = run_deployment(
                        name=deployment_id,
                        parameters=serializable_params,
                        timeout=0  # Non-blocking
                    )
                    logger.info(f"Started flow run with ID: {flow_run.id}")
                except Exception as e:
                    logger.error(f"Failed to start flow run: {str(e)}")
            else:
                if not schedule:
                    logger.warning(f"Failed to update storage path. Flow may fail if paths don't match.")
                    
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
                                logger.info(f"Running deployment execute-workflow-flow/{unique_id}")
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
        logger = get_run_logger()
        
        try:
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
            logger.error(f"Failed to update deployment path: {str(e)}")
            logger.error(traceback.format_exc())
            return False

def condition_propogation(workflow):
    # Placeholder for future implementation
    pass