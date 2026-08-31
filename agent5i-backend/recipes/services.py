import re
import ast
import copy
import math
import traceback
import concurrent.futures
import json
import os
import uuid
import pandas as pd
import numpy as np
from hub.main import main
from hub.schemas.agents_schemas import BaseInput
import logging
from datetime import datetime, date
from .models import ExecutionHistory, ExecutionInterrupt
from administration.models import UserAccess, TokenUsage, Agent, CustomAgent, CustomSupervisorAgent, CustomSequentialAgent
from django.db.models import Sum
from hub.core.toolkit.tools.SendEmailTool import SendEmailTool
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from utils.common import normalize_spaces, log_colored, setup_rich_logging
import operator
from langfuse import propagate_attributes
from langfuse_client import langfuse

# Setup RichHandler for colored logging
setup_rich_logging()


OPERATORS = {
    ">": operator.gt,
    "<": operator.lt,
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    "!=": operator.ne
}


def _derive_expected_output(step: dict) -> str:
    """
    Derive expected_output for the evaluator from step data.
    Order: explicit expected_output/outputExpected -> description -> rules (ruleDescription) -> outputType -> "".
    """
    # 1) Explicit (if present in schema)
    v = step.get("expected_output") or step.get("outputExpected")
    if v:
        return str(v).strip() if v else ""

    # 2) description
    d = step.get("description")
    if d and str(d).strip():
        return str(d).strip()

    # 3) rules (ruleDescription)
    rules = step.get("rules") or []
    if rules:
        parts = [r.get("ruleDescription", "") for r in rules if isinstance(r, dict)]
        if parts:
            return "Task expectations: " + "; ".join(parts)

    # 4) outputType (schema)
    ot = step.get("outputType") or []
    if ot and isinstance(ot, list):
        desc = [{"outputKey": f.get("outputKey"), "outputDescription": f.get("outputDescription")} for f in ot if isinstance(f, dict)]
        if desc:
            return "Expected structure: " + json.dumps(desc)

    return ""


def _make_json_safe(value):
    if isinstance(value, pd.DataFrame):
        normalized_df = value.astype(object).where(pd.notna(value), None)
        return normalized_df.to_dict(orient="records")

    if isinstance(value, pd.Series):
        normalized_series = value.astype(object).where(pd.notna(value), None)
        return normalized_series.tolist()

    if isinstance(value, np.ndarray):
        return _make_json_safe(value.tolist())

    if isinstance(value, np.generic):
        return _make_json_safe(value.item())

    if isinstance(value, dict):
        return {str(key): _make_json_safe(item) for key, item in value.items()}

    if isinstance(value, (list, tuple, set)):
        return [_make_json_safe(item) for item in value]

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None

    return value


class WorkflowEngine:

    def send_secure_email(self, user, flow_id, exec_id):
        # Generate token & encoded user ID
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        secure_link = f"https://{os.environ.get('FRONTEND_HOST')}/recipe/inactive/flowhistory/{flow_id}/{exec_id}"
        message = (
            f"Your input is needed to proceed with the recipe. Kindly click the link below to provide the required details:\n\n"
            f"{secure_link}\n\n"
            "Thank you for your prompt attention to this matter.\n\n"
        )
        return message

    def filter_step_data(self, source_data, field_path, operator, value):
        """
        Filter array/collection data based on field condition.
        
        Args:
            source_data: The data to filter (can be list, dict, or string JSON)
            field_path: Dot-separated field path (e.g., "field" or "user.active")
            operator: Comparison operator ("==", "!=", ">", "<", ">=", "<=")
            value: Value to compare against
            
        Returns:
            Filtered data (same type as input, or original if not filterable)
        """
        # Parse JSON string if needed
        if isinstance(source_data, str):
            try:
                source_data = json.loads(source_data)
            except (json.JSONDecodeError, ValueError):
                # If not valid JSON, return original
                return source_data
        
        # If not a list/array, return as-is (can't filter)
        if not isinstance(source_data, list):
            return source_data
        
        # Get operator function
        op_func = OPERATORS.get(operator)
        if not op_func:
            log_colored('warning', '[FILTER DATA]', f"Unknown filter operator: {operator}, returning original data")
            return source_data
        
        # Filter the array
        filtered_results = []
        initial_count = len(source_data)
        log_colored('info', '[FILTER DATA]', 
                    f"Filtering [bold]{initial_count}[/bold] items with field_path='[cyan]{field_path}[/cyan]', operator='[cyan]{operator}[/cyan]', value=[cyan]{value}[/cyan]")
        
        for idx, item in enumerate(source_data):
            # Handle nested field access (e.g., "user.active")
            field_value = item
            if isinstance(item, dict):
                # Navigate through nested fields
                keys = field_path.split(".")
                for key in keys:
                    if isinstance(field_value, dict) and key in field_value:
                        field_value = field_value[key]
                    else:
                        field_value = None
                        break
            elif isinstance(item, (str, int, float, bool)):
                # If item is a primitive and field_path is empty or matches, use item itself
                if not field_path or field_path == "value":
                    field_value = item
                else:
                    continue
            
            # Compare and filter
            try:
                comparison_result = op_func(field_value, value)
                if comparison_result:
                    filtered_results.append(item)
            except (TypeError, ValueError) as e:
                log_colored('debug', '[FILTER DATA]', f"Error comparing item {idx}: {e}")
                continue
        
        log_colored('info', '[FILTER DATA]', 
                    f"Filtering complete: [bold green]{len(filtered_results)}[/bold green] items matched out of [bold]{initial_count}[/bold] total")
        return filtered_results

    def get_filtered_output(self, op, source_step, current_step):
        """
        Get filtered output for a source step if current step has a filter condition for it.
        
        Args:
            op: Output dictionary from previous steps
            source_step: Step number whose output we're looking for
            current_step: Current step number (to check for filter conditions)
            
        Returns:
            Filtered data if filter exists, None otherwise
        """
        # Check if filtered version exists for current step
        filtered_key = f"{current_step}_filtered_{source_step}"
        if filtered_key in op:
            filtered_data = op[filtered_key]
            item_count = len(filtered_data) if isinstance(filtered_data, list) else 'N/A'
            log_colored('info', '[FILTER DEBUG]',
                       f"Found filtered data for step [bold]{current_step}[/bold] from source [bold]{source_step}[/bold]: [cyan]{type(filtered_data).__name__}[/cyan] with [bold green]{item_count}[/bold green] items")
            return filtered_data
        log_colored('debug', '[FILTER DEBUG]',
                   f"No filtered data found for key '{filtered_key}', will use original data")
        return None

    def replace_output(self, ip, op, _type, current_step=None):
        """
        Replace output placeholders with actual values.
        Supports:
        - #N: Replace with entire output from step N
        - #N.field: Replace with specific field from step N's output dict
        - #N.nested.field: Replace with nested field from step N's output dict
        If current_step is provided and filtered data exists, use filtered data instead of original.
        """
        # Helper function to extract field value from data
        def get_field_value(data, field_path):
            """Extract field value from data using dot-separated field path."""
            if not isinstance(data, dict):
                return None
            keys = field_path.split(".")
            current = data
            for key in keys:
                if isinstance(current, dict) and key in current:
                    current = current[key]
                else:
                    return None
            return current
        
        # Helper function to get step output (with filtered data support)
        def get_step_output(op_index):
            """Get output from step, checking filtered data first if current_step is provided."""
            # Check for filtered version if current_step is provided
            if current_step is not None:
                filtered_data = self.get_filtered_output(op, op_index, current_step)
                if filtered_data is not None:
                    log_colored('info', '[REPLACE OUTPUT]',
                               f"Using [bold green]FILTERED[/bold green] data for step [bold]{current_step}[/bold] from source [bold]{op_index}[/bold]")
                    # Parse if string
                    if isinstance(filtered_data, str):
                        try:
                            return json.loads(filtered_data)
                        except (json.JSONDecodeError, ValueError):
                            return filtered_data
                    return filtered_data
            
            # Get original data
            if op_index in op:
                original_data = op[op_index]
                log_colored('info', '[REPLACE OUTPUT]',
                           f"Using [yellow]ORIGINAL[/yellow] data from step [bold]{op_index}[/bold]: [cyan]{type(original_data).__name__}[/cyan]")
                # Parse if string
                if isinstance(original_data, str):
                    try:
                        return json.loads(original_data)
                    except (json.JSONDecodeError, ValueError):
                        return original_data
                return original_data
            return None
        
        if _type == "json":
            # Check if input is #N.field pattern
            field_match = re.match(r"#(\d+)\.(.+)", ip)
            if field_match:
                op_index = int(field_match.group(1))
                field_path = field_match.group(2)
                
                step_output = get_step_output(op_index)
                if step_output is None:
                    log_colored('warning', '[REPLACE OUTPUT]', f"Step {op_index} output not found in op dictionary")
                    return ip
                
                field_value = get_field_value(step_output, field_path)
                if field_value is None:
                    log_colored('warning', '[REPLACE OUTPUT]', 
                               f"Field '{field_path}' not found in step {op_index} output")
                    return ip
                
                log_colored('info', '[REPLACE OUTPUT]',
                           f"Extracted field '[cyan]{field_path}[/cyan]' from step [bold]{op_index}[/bold]")
                return field_value
            
            # Handle #N pattern (entire output)
            op_index = int(ip.replace("#", ""))
            step_output = get_step_output(op_index)
            if step_output is None:
                log_colored('warning', '[REPLACE OUTPUT]', f"Step {op_index} output not found in op dictionary")
                return ip
            return step_output

        # Handle #input special case first (for loops)
        if "#input" in ip:
            # This should have been handled in execute_step, but handle it here as fallback
            # Return original if we can't process it (shouldn't happen in normal flow)
            return ip
        
        # Handle #N.field patterns in text strings
        # Use regex to find all #N.field patterns
        def replace_field_reference(match):
            """Replace a single #N.field reference."""
            full_match = match.group(0)
            op_index = int(match.group(1))
            field_path = match.group(2)
            
            step_output = get_step_output(op_index)
            if step_output is None:
                log_colored('warning', '[REPLACE OUTPUT]', f"Step {op_index} output not found in op dictionary")
                return full_match  # Return original if step not found
            
            field_value = get_field_value(step_output, field_path)
            if field_value is None:
                log_colored('warning', '[REPLACE OUTPUT]', 
                           f"Field '{field_path}' not found in step {op_index} output")
                return full_match  # Return original if field not found
            
            log_colored('info', '[REPLACE OUTPUT]',
                       f"Extracted field '[cyan]{field_path}[/cyan]' from step [bold]{op_index}[/bold]")
            # Convert to string for text replacement
            if isinstance(field_value, (dict, list)):
                return json.dumps(field_value)
            return str(field_value)
        
        # Replace #N.field patterns first
        ip = re.sub(r"#(\d+)\.([\w.]+)", replace_field_reference, ip)
        
        # Then handle remaining #N patterns (without field access)
        ip_list = re.split(r"(#\d+)", ip)
        for index, ip_split in enumerate(ip_list):
            if "#" in ip_split:
                # Skip #input - it should have been handled earlier
                if ip_split == "#input":
                    continue
                try:
                    op_index = int(ip_split.replace("#", ""))
                except ValueError:
                    # If it's not a valid step number, leave it as-is
                    continue
                
                step_output = get_step_output(op_index)
                if step_output is not None:
                    # Convert to string for text concatenation
                    if isinstance(step_output, (dict, list)):
                        ip_list[index] = json.dumps(step_output)
                    else:
                        ip_list[index] = str(step_output)
                # If step output not found, leave the # reference as-is
        ip = ''.join(ip_list)
        return ip

    def process_input_variables(self, input_variables, op, input_item=None):
        """
        Process input_variables array to replace # references with previous step outputs.
        
        Args:
            input_variables: List of input variable dictionaries with 'name' and 'input' keys
            op: Output from previous steps (list)
            input_item: Current input item for loops (optional)
            
        Returns:
            Processed list of input variables with # references replaced
        """
        if not input_variables:
            return input_variables
        
        processed_vars = []
        for var in input_variables:
            processed_var = var.copy()
            if "input" in processed_var:
                ip = normalize_spaces(processed_var["input"])
                if ip:
                    # Process special #input reference for loops
                    if ip == "#input" and input_item is not None:
                        ip = str(input_item)
                    elif "#" in ip:
                        # Determine field_type from var dict (check both 'field_type' and 'type') or default to "text"
                        field_type = processed_var.get("field_type") or processed_var.get("type", "text")
                        # Note: current_step not available in this context, will be passed from execute_step
                        ip = self.replace_output(ip, op, field_type)
                    processed_var["input"] = ip
            processed_vars.append(processed_var)
        return processed_vars

    def execution_history(self, process, **kwargs):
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

    def execute_step(self, step, user, recipe, execution, op, stepwise_status, input_item=None, loop_count=None, session_id=None):
        """Execute a single workflow step with common logic for both regular and loop execution"""
        tokens_consumed = 0
        
        step_number = step["step"]
        agent_name = step.get("name", "Unknown")
        
        # Log step start
        step_id = f"{step_number}.{loop_count}" if loop_count else step_number
        log_colored('info', f'[STEP {step_id}]', f"{'='*80}")
        log_colored('info', f'[STEP {step_id}]', f"Starting execution of agent: [bold]{agent_name}[/bold]")
        log_colored('info', f'[STEP {step_id}]', f"Available outputs from previous steps: [cyan]{list(op.keys())}[/cyan]")
        if input_item is not None:
            log_colored('info', f'[STEP {step_id}]', f"Loop input item: [cyan]{str(input_item)[:200]}[/cyan]")
        log_colored('info', f'[STEP {step_id}]', f"{'='*80}")

        # ------------- CONDITIONS IN RECIPE -------------
        # Separate filter conditions from boolean conditions
        filter_conditions = []
        boolean_conditions = []
        
        if "conditions" in step:
            for condition in step["conditions"]:
                # Check if this is a filter condition (has filter_type and source_step)
                if condition.get("filter_type") == "data" and "source_step" in condition:
                    filter_conditions.append(condition)
                # Only process as boolean condition if it has left_operand and right_operand
                elif "left_operand" in condition and "right_operand" in condition:
                    boolean_conditions.append(condition)
        
        # Process filter conditions first (before boolean conditions)
        # Filter conditions filter data from previous step outputs
        if filter_conditions:
            try:
                for filter_condition in filter_conditions:
                    source_step = filter_condition.get("source_step")
                    field_path = filter_condition.get("field", "")
                    operator = filter_condition.get("operator", "==")
                    value = filter_condition.get("value")
                    
                    if source_step is None:
                        continue
                    
                    # Get source step output
                    source_output = op.get(source_step)
                    if source_output is None:
                        log_colored('warning', f'[STEP {step_id}]', 
                                   f"Source step [bold]{source_step}[/bold] output not found for filtering")
                        continue
                    
                    # Ensure source_output is parsed if it's a string
                    if isinstance(source_output, str):
                        try:
                            source_output = json.loads(source_output)
                        except (json.JSONDecodeError, ValueError):
                            log_colored('warning', f'[STEP {step_id}]', 
                                       f"Source step [bold]{source_step}[/bold] output is not valid JSON, cannot filter")
                            continue
                    
                    # Log before filtering
                    source_type = type(source_output).__name__
                    source_preview = str(source_output)[:200] if not isinstance(source_output, (dict, list)) else f"{source_type} with {len(source_output) if isinstance(source_output, list) else 'N/A'} items"
                    log_colored('info', f'[STEP {step_id}]',
                               f"Source step [bold]{source_step}[/bold] output before filtering: [cyan]{source_type}[/cyan] - {source_preview}")
                    
                    # Filter the data
                    filtered_data = self.filter_step_data(
                        source_output, field_path, operator, value
                    )
                    
                    # Store filtered data with key: "{current_step}_filtered_{source_step}"
                    filtered_key = f"{step_number}_filtered_{source_step}"
                    op[filtered_key] = filtered_data
                    
                    item_count = len(filtered_data) if isinstance(filtered_data, list) else 1
                    log_colored('info', f'[STEP {step_id}]',
                               f"[bold green]Filtered step {source_step} data[/bold green] "
                               f"(field=[cyan]{field_path}[/cyan], operator=[cyan]{operator}[/cyan], value=[cyan]{value}[/cyan]) "
                               f"→ [bold green]{item_count} items[/bold green]")
                    log_colored('info', f'[STEP {step_id}]',
                               f"Stored filtered data with key: '[cyan]{filtered_key}[/cyan]'")
            except Exception as e:
                # Continue execution even if filtering fails
                pass
        
        # Process boolean conditions (skip step if condition fails)
        final_condition = True
        for condition in boolean_conditions:
            op_func = OPERATORS.get(condition["operator"])
            if not op_func:
                log_colored('warning', f'[STEP {step_id}]', 
                           f"Unknown operator: [cyan]{condition.get('operator')}[/cyan]")
                continue
            
            result = op_func(condition["left_operand"], condition["right_operand"])
            if result is False:
                log_colored('info', f'[STEP {step_id}]',
                           f"Step stopped - condition did not match: "
                           f"[cyan]{condition['left_operand']}[/cyan] [bold]{condition['operator']}[/bold] [cyan]{condition['right_operand']}[/cyan]")
                final_condition = False
                break

        if final_condition is False:
            log_colored('info', f'[STEP {step_id}]', 
                       f"[yellow]Step skipped due to condition failure[/yellow]")
            return None, 0

        # ------------- CHECK USER INTERRUPT -------------
        if "interrupt" in step and step["interrupt"] is True:
            if recipe is None or execution is None:
                # In ad-hoc/non-persisted executions we cannot generate a secure link or store
                # interrupt state, so we still return a consistent interrupt signal.
                stepwise_status.append({"step": step_id, "status": "interrupted", "metainfo": {}})
                log_colored(
                    'warning',
                    f'[STEP {step_id}]',
                    "[yellow]Interrupt requested without recipe/execution context; "
                    "returning interrupted state without persistence[/yellow]"
                )
                return "Interrupted", 0
                
            link = self.send_secure_email(user, flow_id=recipe.id, exec_id=execution.id)

            email_tool = SendEmailTool()
            email_tool._run(
                subject=f'Input Required for {recipe.name}',
                body=link,
                to_email=user.email
            )
            ExecutionInterrupt.objects.update_or_create(
                exec_history=execution,
                defaults={'output': op}
            )

            # Format step ID based on whether it's a loop iteration
            stepwise_status.append({"step": step_id, "status": "interrupted", "metainfo": {}})
            log_colored('info', f'[STEP {step_id}]', f"[yellow]Step interrupted - waiting for user input[/yellow]")
            return "Interrupted", 0

        # ------------- METADATA CREATION -------------
        metadata = {"mode": "single", "chat_history": []}
        metadata["user_id"] = user.pk
        metadata["username"] = user.username
        # Add session_id to metadata for tracing
        if session_id:
            metadata["session_id"] = session_id
        agent_name = step["name"]
        custom_name = ""
        input_vars = []

        # Add special loop data if provided
        if input_item is not None:
            metadata["input_item"] = input_item

        # Add metadata from step
        if "rules" in step:
            metadata["rules"] = step["rules"]
        if "outputType" in step:
            metadata["outputType"] = step["outputType"]
        if "tools" in step:
            metadata["tools"] = step["tools"]
        if "use_mcp_tools" in step:
            metadata["use_mcp_tools"] = step["use_mcp_tools"]
        if "mcp_tools" in step:
            metadata["mcp_tools"] = step["mcp_tools"]

        # ------------- USER INPUT MANIPULATION -------------
        model_param = None
        for input_param in step.get("input_params", []):
            # Special handling for model parameter - extract it as a dict (like agents/views.py)
            if input_param.get("name") == "model":
                model_param = input_param.copy()
                # Process the input value if present
                if "input" in input_param:
                    ip = normalize_spaces(input_param["input"])
                    if ip:
                        # Process special #input reference for loops
                        if ip == "#input" and input_item is not None:
                            ip = str(input_item)
                        elif "#" in ip:
                            ip = self.replace_output(ip, op, input_param.get("field_type", "text"), current_step=step_number)
                        model_param["input"] = ip
                continue
            
            if "input" in input_param:
                ip = normalize_spaces(input_param["input"])
            else:
                input_param["input"] = None
                ip = ""

            if ip:
                # Process special #input reference for loops
                if ip == "#input" and input_item is not None:
                    # Exact match - entire input is #input
                    if isinstance(input_item, (dict, list)):
                        ip = json.dumps(input_item)
                    else:
                        ip = str(input_item)
                elif "#" in ip:
                    # IMPORTANT: For Python code (contains escape sequences like \n), skip normalize_spaces
                    # and handle escape sequences. Check for \n or \t which indicate code with formatting.
                    original_input = input_param["input"]
                    if '\n' in original_input or '\t' in original_input or r'\n' in original_input or r'\t' in original_input:
                        # This is likely Python code - unescape without normalizing spaces
                        # Re-read the original input to preserve whitespace
                        ip = original_input
                        # Replace non-breaking spaces (U+00A0) with regular spaces
                        ip = ip.replace('\xa0', ' ')
                        ip = ip.replace(r'\n', '\n').replace(r'\t', '\t').replace(r'\r', '\r')
                        ip = ip.replace(r'\"', '"').replace(r"\'", "'")
                    else:
                        # Non-code input: use normalized version and apply standard escape handling
                        ip = ip.replace(r'\n', '\n').replace(r'\t', '\t').replace(r'\r', '\r')
                        ip = ip.replace(r'\"', '"').replace(r"\'", "'")
                    
                    # Handle embedded #input references for loops (before other # substitutions)
                    if input_item is not None and "#input" in ip:
                        if isinstance(input_item, (dict, list)):
                            input_item_str = json.dumps(input_item)
                        else:
                            input_item_str = str(input_item)
                        ip = ip.replace("#input", input_item_str)
                    
                    ip = self.replace_output(ip, op, input_param.get("field_type", "text"), current_step=step_number)

                input_vars.append({"name": input_param["name"], "input": ip})
                metadata[input_param["name"]] = ip
        
        # Set model in metadata as a dictionary (matching agents/views.py behavior)
        if model_param is not None:
            metadata["model"] = model_param

        # Process user input with special handling for loop items
        user_ip = ""
        if "user_input" in step:
            user_ip = step["user_input"]
            # Process special #input reference for loops (even when part of a larger string)
            if input_item is not None and "#input" in user_ip:
                # Convert input_item to string, preserving JSON structure for dict/list
                if isinstance(input_item, (dict, list)):
                    input_item_str = json.dumps(input_item, indent=2)
                else:
                    input_item_str = str(input_item)
                user_ip = user_ip.replace("#input", input_item_str)
            elif "#" in user_ip:
                user_ip = self.replace_output(user_ip, op, "text", current_step=step_number)
        
        # Log processed input parameters
        if input_vars:
            log_colored('info', f'[STEP {step_id}]', "Processing input parameters:")
            for var in input_vars:
                param_name = var.get("name", "unknown")
                param_input = var.get("input", "")
                if "#" in str(param_input):
                    log_colored('info', f'[STEP {step_id}]',
                               f"  [cyan]{param_name}[/cyan]: references step output [bold cyan]{param_input}[/bold cyan]")
                elif param_input:
                    preview = str(param_input)[:100] if len(str(param_input)) > 100 else param_input
                    log_colored('info', f'[STEP {step_id}]',
                               f"  [cyan]{param_name}[/cyan]: static value {preview}")
        
        if user_ip:
            preview = str(user_ip)[:200] if len(str(user_ip)) > 200 else user_ip
            log_colored('info', f'[STEP {step_id}]', f"User input: {preview}")

        # ------------- CUSTOM AGENT -------------
        if "agent_type" in step:
            if step["agent_type"] == "custom-agent":
                custom_name = "SkeletonGraphAgent"
                metadata["agent_name"] = step.get("agent_name") or step.get("name")
                metadata["system_prompt"] = step["system_prompt"]
                metadata["input_variables"] = input_vars
                metadata["use_mcp_tools"] = step.get("use_mcp_tools", False)
                metadata["mcp_tools"] = step.get("mcp_tools", [])
                if step.get("evaluatorSwitch") is True:
                    metadata["evaluator_switch"] = True
                    metadata["expected_output"] = _derive_expected_output(step)
                    metadata["evaluator_max_retries"] = int(step.get("evaluator_max_retries", 1))
            elif step["agent_type"] == "custom-supervisor":
                custom_name = "SupervisorGraphAgent"
                # Get supervisor agent configuration from step
                supervisor_config = step.get("supervisor_config", {}).copy()
                workers_config = step.get("workers_config", [])
                max_iterations = int(step.get("max_iterations", 10))
                logging_config = step.get("logging_config", {})

                # Handle input_params in supervisor_config (convert to input_variables format)
                if "input_params" in supervisor_config and "input_variables" not in supervisor_config:
                    # Convert input_params to input_variables format
                    input_params = supervisor_config.pop("input_params", [])
                    supervisor_config["input_variables"] = input_params

                # Process supervisor_config input_variables with # replacement
                if "input_variables" in supervisor_config:
                    processed_supervisor_vars = []
                    for var in supervisor_config["input_variables"]:
                        processed_var = var.copy()
                        if "input" in processed_var:
                            ip = normalize_spaces(processed_var["input"])
                            if ip:
                                if ip == "#input" and input_item is not None:
                                    ip = str(input_item)
                                elif "#" in ip:
                                    field_type = processed_var.get("field_type") or processed_var.get("type", "text")
                                    ip = self.replace_output(ip, op, field_type, current_step=step_number)
                                processed_var["input"] = ip
                        processed_supervisor_vars.append(processed_var)
                    supervisor_config["input_variables"] = processed_supervisor_vars

                # Process workers_config input_variables with # replacement
                processed_workers_config = []
                for worker in workers_config:
                    processed_worker = worker.copy()
                    if "input_variables" in processed_worker:
                        processed_worker_vars = []
                        for var in processed_worker["input_variables"]:
                            processed_var = var.copy()
                            if "input" in processed_var:
                                ip = normalize_spaces(processed_var["input"])
                                if ip:
                                    if ip == "#input" and input_item is not None:
                                        ip = str(input_item)
                                    elif "#" in ip:
                                        field_type = processed_var.get("field_type") or processed_var.get("type", "text")
                                        ip = self.replace_output(ip, op, field_type, current_step=step_number)
                                    processed_var["input"] = ip
                            processed_worker_vars.append(processed_var)
                        processed_worker["input_variables"] = processed_worker_vars
                    processed_workers_config.append(processed_worker)
                workers_config = processed_workers_config

                # Parse input_variables if present
                input_variables = step.get("input_variables", [])
                if isinstance(input_variables, str):
                    input_variables = json.loads(input_variables)
                
                # Process step-level input_variables with # replacement
                processed_input_vars = []
                for var in input_variables:
                    processed_var = var.copy()
                    if "input" in processed_var:
                        ip = normalize_spaces(processed_var["input"])
                        if ip:
                            if ip == "#input" and input_item is not None:
                                ip = str(input_item)
                            elif "#" in ip:
                                field_type = processed_var.get("field_type") or processed_var.get("type", "text")
                                ip = self.replace_output(ip, op, field_type, current_step=step_number)
                            processed_var["input"] = ip
                    processed_input_vars.append(processed_var)
                input_variables = processed_input_vars

                # Build metadata for SupervisorGraphAgent (similar to agents/views.py)
                supervisor_metadata = {
                    "mode": "single",
                    "supervisor": supervisor_config,
                    "workers": workers_config,
                    "max_iterations": max_iterations,
                    "logging_config": logging_config,
                    "user_id": user.pk,
                    "username": user.username,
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

                # Process nodes_config input_variables with # replacement
                processed_nodes_config = []
                for node in nodes_config:
                    processed_node = node.copy()
                    if "input_variables" in processed_node:
                        processed_node_vars = []
                        for var in processed_node["input_variables"]:
                            processed_var = var.copy()
                            if "input" in processed_var:
                                ip = normalize_spaces(processed_var["input"])
                                if ip:
                                    if ip == "#input" and input_item is not None:
                                        ip = str(input_item)
                                    elif "#" in ip:
                                        field_type = processed_var.get("field_type") or processed_var.get("type", "text")
                                        ip = self.replace_output(ip, op, field_type, current_step=step_number)
                                    processed_var["input"] = ip
                            processed_node_vars.append(processed_var)
                        processed_node["input_variables"] = processed_node_vars
                    processed_nodes_config.append(processed_node)
                nodes_config = processed_nodes_config

                # Parse input_variables if present
                input_variables = step.get("input_variables", [])
                if isinstance(input_variables, str):
                    input_variables = json.loads(input_variables)
                
                # Process step-level input_variables with # replacement
                processed_input_vars = []
                for var in input_variables:
                    processed_var = var.copy()
                    if "input" in processed_var:
                        ip = normalize_spaces(processed_var["input"])
                        if ip:
                            if ip == "#input" and input_item is not None:
                                ip = str(input_item)
                            elif "#" in ip:
                                field_type = processed_var.get("field_type") or processed_var.get("type", "text")
                                ip = self.replace_output(ip, op, field_type, current_step=step_number)
                            processed_var["input"] = ip
                    processed_input_vars.append(processed_var)
                input_variables = processed_input_vars

                # Build metadata for SequentialGraphAgent
                sequential_metadata = {
                    "mode": "single",
                    "nodes": nodes_config,
                    "logging_config": logging_config,
                    "user_id": user.pk,
                    "username": user.username,
                    "chat_history": metadata.get("chat_history", []),
                    "input_variables": input_variables,
                    "use_mcp_tools": step.get("use_mcp_tools", False)
                }
                metadata = sequential_metadata

        # ------------- EXECUTE -------------
        if custom_name:
            new_agent_name = custom_name
        else:
            new_agent_name = agent_name

        # Add agent metadata for tracing - this will flow to SkeletonGraphAgent and other agents
        # Ensure metadata includes the actual agent name for Langfuse tracing
        if "agent_name" not in metadata:
            metadata["agent_name"] = agent_name
        
        # Add step context to metadata for better tracing
        metadata["step_number"] = step_number
        metadata["session_id"] = session_id

        input_payload = BaseInput(
            sender="1f23a2b7-97e3-4cfe-b6e0-1f0af3ca2d51",
            type=step["type"],
            name=new_agent_name,
            user_input=user_ip,
            metadata=metadata
        )

        log_colored('info', f'[STEP {step_id}]', f"{'='*80}")
        log_colored('info', f'[STEP {step_id}]',
                   f"Executing agent '[bold]{new_agent_name}[/bold]' (type: [cyan]{step.get('agent_type', 'standard')}[/cyan])")
        result = main(input_payload)
        success_status = "[bold green]success: True[/bold green]" if result.get('success', False) else "[bold red]success: False[/bold red]"
        log_colored('info', f'[STEP {step_id}]', f"Agent execution completed - {success_status}")

        # ------------- PROCESS RESULT -------------
        if isinstance(result, str):
            result = {
                "success": False,
                "message": result,
                "metainfo": {"error": "Tool returned string instead of dict"}
            }
        if result["success"]:
            tokens_consumed = result["metainfo"]["total_tokens"]
            result["message"] = _make_json_safe(result.get("message", ""))
            
            # Log agent output
            output_message = result.get("message", "")
            output_type = type(output_message).__name__
            log_colored('info', f'[STEP {step_id}]', f"{'='*80}")
            log_colored('info', f'[STEP {step_id}]',
                       f"Agent output type: [cyan]{output_type}[/cyan]")
            if isinstance(output_message, (dict, list)):
                item_count = len(output_message) if isinstance(output_message, list) else 'N/A'
                output_preview = str(output_message)[:500]
                log_colored('info', f'[STEP {step_id}]',
                           f"Agent output preview ({item_count} items): {output_preview}")
            else:
                output_preview = str(output_message)[:500]
                log_colored('info', f'[STEP {step_id}]',
                           f"Agent output: {output_preview}")
            log_colored('info', f'[STEP {step_id}]', f"{'='*80}")
            
            stepwise_status.append({
                "step": step_id,
                "status": "success",
                "metainfo": result["metainfo"]
            })
            
            # Log generated data
            output_preview = str(result["message"])[:200] if len(str(result["message"])) > 200 else str(result["message"])
            log_colored('info', f'[STEP {step_id}]',
                       f"[bold green]Generated data stored in op[{step_number}][/bold green]: {output_preview}")
            log_colored('info', f'[STEP {step_id}]',
                       f"[bold green]Step completed successfully[/bold green]. Tokens consumed: [bold green]{tokens_consumed}[/bold green]")
            log_colored('info', f'[STEP {step_id}]', f"{'='*80}")

            # Token Usage Capture
            if step["type"] == "agents":
                # Initialize variables to None to avoid UnboundLocalError
                agent = None
                agent_custom = None
                agent_custom_supervisor = None
                agent_custom_sequential = None
                
                try:
                    if "agent_type" in step:
                        if step["agent_type"] == "custom" or step["agent_type"] == "custom-agent":
                            agent_custom = CustomAgent.objects.get(name=agent_name)
                        elif step["agent_type"] == "custom-supervisor":
                            agent_custom_supervisor = CustomSupervisorAgent.objects.get(name=agent_name)
                        elif step["agent_type"] == "custom-sequential":
                            agent_custom_sequential = CustomSequentialAgent.objects.get(name=agent_name)
                        else:
                            agent = Agent.objects.get(name=agent_name)
                    else:
                        # Default to regular agent if agent_type is not specified
                        agent = Agent.objects.get(name=agent_name)
                except (CustomAgent.DoesNotExist, CustomSupervisorAgent.DoesNotExist, 
                        CustomSequentialAgent.DoesNotExist, Agent.DoesNotExist) as e:
                    # Agent doesn't exist in database - still track token usage but without agent reference
                    log_colored('warning', f'[STEP {step_id}]', f"Agent '{agent_name}' not found in database, tracking token usage without agent reference")
                
                # Build token_usage_data - always create for agent steps to track costs
                token_usage_data = {
                    "user": user,
                    "cost": result["metainfo"]["total_cost"],
                    "token_count": result["metainfo"]["total_tokens"],
                    "status": True,
                    "source": "workflow",
                }
                
                # Only include agent field if it's set
                if agent:
                    token_usage_data["agent"] = agent
                if agent_custom:
                    token_usage_data["custom_agent"] = agent_custom
                if agent_custom_supervisor:
                    token_usage_data["custom_supervisor"] = agent_custom_supervisor
                if agent_custom_sequential:
                    token_usage_data["custom_sequential"] = agent_custom_sequential
                
                # Always create token usage for agent steps (even if agent not in DB)
                if recipe:
                    token_usage_data["recipe"] = recipe
                if execution:
                    token_usage_data["execution"] = execution
                TokenUsage.objects.create(**token_usage_data)

            step_output = result.get("file_path") or result["message"]
            return step_output, tokens_consumed
        else:
            log_colored('error', f'[STEP {step_id}]',
                       f"[bold red]Step failed[/bold red]: {result.get('message', 'Unknown error')}")
            if step["type"] == "agents":
                # Initialize variables to None to avoid UnboundLocalError
                agent = None
                agent_custom = None
                agent_custom_supervisor = None
                agent_custom_sequential = None
                
                try:
                    if "agent_type" in step:
                        if step["agent_type"] == "custom" or step["agent_type"] == "custom-agent":
                            agent_custom = CustomAgent.objects.get(name=agent_name)
                        elif step["agent_type"] == "custom-supervisor":
                            agent_custom_supervisor = CustomSupervisorAgent.objects.get(name=agent_name)
                        elif step["agent_type"] == "custom-sequential":
                            agent_custom_sequential = CustomSequentialAgent.objects.get(name=agent_name)
                        else:
                            agent = Agent.objects.get(name=agent_name)
                    else:
                        # Default to regular agent if agent_type is not specified
                        agent = Agent.objects.get(name=agent_name)
                except (CustomAgent.DoesNotExist, CustomSupervisorAgent.DoesNotExist, 
                        CustomSequentialAgent.DoesNotExist, Agent.DoesNotExist) as e:
                    # Agent doesn't exist in database - still track token usage but without agent reference
                    log_colored('warning', f'[STEP {step_id}]', f"Agent '{agent_name}' not found in database, tracking token usage without agent reference")
                
                # Build token_usage_data - always create for agent steps to track failures
                token_usage_data = {
                    "user": user,
                    "status": False,
                    "source": "workflow",
                }
                
                # Only include agent field if it's set
                if agent:
                    token_usage_data["agent"] = agent
                if agent_custom:
                    token_usage_data["custom_agent"] = agent_custom
                if agent_custom_supervisor:
                    token_usage_data["custom_supervisor"] = agent_custom_supervisor
                if agent_custom_sequential:
                    token_usage_data["custom_sequential"] = agent_custom_sequential
                
                # Always create token usage for agent steps (even if agent not in DB)
                if recipe:
                    token_usage_data["recipe"] = recipe
                if execution:
                    token_usage_data["execution"] = execution
                TokenUsage.objects.create(**token_usage_data)
            log_colored('error', f'[STEP {step_id}]', f"{'='*80}")
            raise Exception(f'{agent_name} did not run successfully due to {result["message"]}')

    def process_loop(self, data_nodes, step, steps_to_loop, loop_step_number, start_step, stepwise_status, user, recipe, execution, op, session_id=None):
        """Process a loop with multiple iterations over input data"""
        tokens_consumed = 0

        # Extract data for loop execution
        step_data = [s["data"] for s in data_nodes if s["data"]["step"] in steps_to_loop]
        nested_steps_to_skip = set()
        input_params = step["input_params"]
        print(input_params)
        print("!" * 100)

        # Create a copy of the input parameters to avoid modifying the original
        input_params_copy = copy.deepcopy(input_params)

        for input_param in input_params_copy:
            if "input" in input_param and input_param["input"] and "#" in str(input_param["input"]):
                # Apply output replacement on input parameters
                # Note: loop_step_number is the step number for the loop, use it for filtered data lookup
                input_param["input"] = self.replace_output(
                    input_param["input"],
                    op,
                    input_param.get("field_type", "text"),
                    current_step=loop_step_number
                )

        input_data_raw = next(p["input"] for p in input_params_copy if p["name"] == "data")
        
        # Handle different data formats
        # If it's already a list/dict, use it directly
        if isinstance(input_data_raw, (list, dict)):
            input_data = input_data_raw
        # If it's a string, try to parse it
        elif isinstance(input_data_raw, str):
            try:
                # First try JSON parsing
                input_data = json.loads(input_data_raw)
            except (json.JSONDecodeError, ValueError):
                try:
                    # Then try ast.literal_eval
                    input_data = ast.literal_eval(input_data_raw)
                except (ValueError, SyntaxError):
                    # If both fail, treat as single item
                    input_data = [input_data_raw]
        else:
            # If it's not a string or list/dict, wrap it in a list
            input_data = [input_data_raw]
        
        # Extract list from nested structures (e.g., {'records': [...]})
        if isinstance(input_data, dict):
            # Look for common keys that might contain the list
            for key in ['records', 'data', 'items', 'list', 'array']:
                if key in input_data and isinstance(input_data[key], list):
                    input_data = input_data[key]
                    break
            # If no common key found, try to get the first list value
            if not isinstance(input_data, list):
                for value in input_data.values():
                    if isinstance(value, list):
                        input_data = value
                        break
                    # If value is a string that looks like JSON, try parsing it
                    elif isinstance(value, str) and (value.strip().startswith('[') or value.strip().startswith('{')):
                        try:
                            parsed = json.loads(value)
                            if isinstance(parsed, list):
                                input_data = parsed
                                break
                        except (json.JSONDecodeError, ValueError):
                            pass
        
        # Ensure input_data is a list
        if not isinstance(input_data, list):
            # If it's a single item, wrap it in a list
            input_data = [input_data]
        
        # If the list contains strings that look like JSON, parse them
        parsed_input_data = []
        for item in input_data:
            if isinstance(item, str):
                # Check if it's a JSON string
                item_stripped = item.strip()
                if item_stripped.startswith('[') or item_stripped.startswith('{'):
                    try:
                        parsed_item = json.loads(item)
                        # If parsed item is a list, extend the parsed_input_data
                        if isinstance(parsed_item, list):
                            parsed_input_data.extend(parsed_item)
                        else:
                            parsed_input_data.append(parsed_item)
                    except (json.JSONDecodeError, ValueError):
                        parsed_input_data.append(item)
                else:
                    parsed_input_data.append(item)
            else:
                parsed_input_data.append(item)
        
        input_data = parsed_input_data
        
        log_colored('info', f'[LOOP {loop_step_number}]',
                   f"Extracted [bold]{len(input_data)}[/bold] items to process in loop")
        
        # Storage for outputs from each iteration
        step_wise_loop_output = {}

        # ------------------------------------------------------------------
        # Parallel execution switch, read straight off the for-loop-start node.
        #   "parallel": true/false   -> run iterations concurrently (threads)
        #   "batch_size": <int>       -> how many iterations run at once
        # ------------------------------------------------------------------
        run_parallel = bool(step.get("parallel", False))
        try:
            batch_size = max(1, int(step.get("batch_size", 5)))
        except (TypeError, ValueError):
            batch_size = 5

        # Interrupt (human-in-the-loop) steps mutate the shared `execution`
        # object and expect to be the only thing running at that moment.
        # Force this loop back to sequential mode if that's the case.
        has_interrupt_step = any(s.get("interrupt") is True for s in step_data)
        if run_parallel and has_interrupt_step:
            log_colored('warning', f'[LOOP {loop_step_number}]',
                        "'parallel' is true but a step inside this loop has "
                        "interrupt=true; running this loop sequentially instead.")
            run_parallel = False

        def merge_iteration_result(loop_count, iter_result):
            for step_num, result in iter_result["outputs"].items():
                if step_num not in step_wise_loop_output:
                    step_wise_loop_output[step_num] = {}
                step_wise_loop_output[step_num][loop_count] = result
                # Also publish into the shared op so steps AFTER the loop can
                # see the latest value (matches original sequential behaviour,
                # final consolidated value is written again below anyway).
                op[step_num] = result
            stepwise_status.extend(iter_result["stepwise_status"])

        loop_count = 0

        if not run_parallel:
            # ----- sequential: unchanged behaviour, one item at a time -----
            for input_item in input_data:
                loop_count += 1
                if isinstance(input_item, (dict, list)):
                    input_item_str = json.dumps(input_item)
                else:
                    input_item_str = str(input_item)

                # Store the loop input in op so it can be referenced
                op[loop_step_number] = input_item_str
                input_item_for_step = input_item if isinstance(input_item, (dict, list)) else input_item_str

                iter_result, iter_tokens = self._process_loop_iteration(
                    data_nodes, step_data, nested_steps_to_skip, loop_step_number,
                    start_step, user, recipe, execution, op, input_item_for_step,
                    loop_count, session_id
                )

                if iter_result["status"] == "interrupted":
                    return "Interrupted", tokens_consumed

                tokens_consumed += iter_tokens
                merge_iteration_result(loop_count, iter_result)

        else:
            # ----- parallel: N iterations at a time, each against its own -----
            # ----- LOCAL COPY of `op` so #N references inside the loop    -----
            # ----- can't cross-contaminate between concurrently-running   -----
            # ----- iterations.                                            -----
            items = list(enumerate(input_data, start=1))  # [(loop_count, input_item), ...]
            interrupted = False

            for batch_start in range(0, len(items), batch_size):
                batch = items[batch_start: batch_start + batch_size]

                with concurrent.futures.ThreadPoolExecutor(max_workers=len(batch)) as executor:
                    futures = {}
                    for batch_loop_count, input_item in batch:
                        if isinstance(input_item, (dict, list)):
                            input_item_str = json.dumps(input_item)
                        else:
                            input_item_str = str(input_item)
                        input_item_for_step = input_item if isinstance(input_item, (dict, list)) else input_item_str

                        local_op = copy.deepcopy(op)
                        local_op[loop_step_number] = input_item_str

                        future = executor.submit(
                            self._process_loop_iteration,
                            data_nodes, step_data, nested_steps_to_skip, loop_step_number,
                            start_step, user, recipe, execution, local_op, input_item_for_step,
                            batch_loop_count, session_id
                        )
                        futures[future] = batch_loop_count

                    # Merge results back in loop_count order, not completion order,
                    # so behaviour stays deterministic regardless of thread timing.
                    results_by_count = {}
                    for future in concurrent.futures.as_completed(futures):
                        batch_loop_count = futures[future]
                        results_by_count[batch_loop_count] = future.result()

                for batch_loop_count, _ in batch:
                    iter_result, iter_tokens = results_by_count[batch_loop_count]
                    if iter_result["status"] == "interrupted":
                        interrupted = True
                    tokens_consumed += iter_tokens
                    merge_iteration_result(batch_loop_count, iter_result)

                if interrupted:
                    return "Interrupted", tokens_consumed

            loop_count = len(items)

        # Process all loop outputs after iterations are complete
        print("*" * 50)
        print(step_wise_loop_output)
        print("*" * 50)
        
        def parse_json_if_string(value):
            """Parse JSON string to object, return as-is if already object or not valid JSON."""
            if isinstance(value, str):
                try:
                    return json.loads(value)
                except (json.JSONDecodeError, TypeError):
                    return value
            return value
        
        for step_number in step_wise_loop_output:
            if step_wise_loop_output[step_number]:
                op[step_number] = step_wise_loop_output[step_number]
                if isinstance(op[step_number], dict):
                    # Convert dictionary to list, parsing JSON strings to objects
                    parsed_values = [parse_json_if_string(v) for v in op[step_number].values()]
                    op[step_number] = json.dumps(parsed_values)

        # Set the final output of the loop step to be the consolidated output of the last step in the loop
        if steps_to_loop:
            last_loop_step = steps_to_loop[-1]
            # Get the consolidated list of outputs from the last step in the loop
            if last_loop_step in step_wise_loop_output and step_wise_loop_output[last_loop_step]:
                # Get all outputs from all iterations as a list
                raw_list = list(step_wise_loop_output[last_loop_step].values())
                # Parse JSON strings to objects to avoid double-serialization
                consolidated_list = [parse_json_if_string(item) for item in raw_list]
                # Store as JSON string for the for-loop-end (step loop_step_number + 1)
                op[loop_step_number + 1] = json.dumps(consolidated_list) if consolidated_list else ""
                # Also set the loop start step output to the consolidated list
                op[loop_step_number] = json.dumps(consolidated_list) if consolidated_list else ""
            else:
                # Fallback to the processed output if available
                op[loop_step_number] = op.get(last_loop_step, "")
                op[loop_step_number + 1] = op.get(last_loop_step, "")

        # Add status entries for for-loop-start and for-loop-end steps
        stepwise_status.append({
            "step": loop_step_number,
            "status": "success",
            "metainfo": {"loop_completed": True, "tokens": tokens_consumed}
        })
        
        # Add status for for-loop-end step (loop_step_number + 1)
        stepwise_status.append({
            "step": loop_step_number + 1,
            "status": "success",
            "metainfo": {"loop_end_completed": True}
        })

        return None, tokens_consumed

    def _process_loop_iteration(self, data_nodes, step_data, nested_steps_to_skip, loop_step_number,
                                 start_step, user, recipe, execution, local_op, input_item_for_step,
                                 loop_count, session_id=None):
        """
        Run every step that belongs to ONE loop iteration, sequentially, against
        `local_op`. In sequential mode `local_op` IS the shared `op` dict (passed
        by reference), which reproduces the original behaviour exactly. In
        parallel mode each iteration gets its OWN deep copy of `op`, so #N
        references made by a later step inside the loop to an earlier step of
        the SAME iteration resolve correctly, even while other iterations are
        running concurrently on their own copies.

        Returns (iter_result, tokens_consumed) where iter_result is:
            {"status": "success" | "interrupted", "outputs": {step_num: result},
             "stepwise_status": [...]}
        """
        iter_tokens = 0
        iter_outputs = {}
        local_status = []
        local_skip = set(nested_steps_to_skip)

        for loop_step in step_data:
            step_num = loop_step["step"]

            if step_num in local_skip:
                continue

            if start_step and step_num < start_step:
                local_status.append({
                    "step": f"{step_num}.{loop_count}",
                    "status": "success",
                    "metainfo": {}
                })
                continue

            if loop_step["type"] == "for-loop-end":
                continue

            if loop_step["type"] == "for-loop-start":
                nested_steps = loop_step.get("loopingSteps", [])
                nested_end_step = loop_step.get("endNodeId")
                if nested_end_step is not None:
                    try:
                        local_skip.add(int(nested_end_step))
                    except (TypeError, ValueError):
                        pass
                local_skip.update(nested_steps)

                # A nested loop inherits this iteration's isolated `local_op`,
                # and reads its own "parallel"/"batch_size" fields off
                # loop_step, so nested loops can be parallel too.
                nested_status, nested_tokens = self.process_loop(
                    data_nodes, loop_step, nested_steps, step_num,
                    start_step, local_status, user, recipe, execution, local_op, session_id
                )

                if nested_status == "Interrupted":
                    return {"status": "interrupted", "outputs": iter_outputs,
                            "stepwise_status": local_status}, iter_tokens

                iter_tokens += nested_tokens

                if nested_steps:
                    nested_last_step = nested_steps[-1]
                    nested_output = local_op.get(nested_last_step)
                    if nested_output is not None:
                        iter_outputs[nested_last_step] = nested_output
                continue

            result, step_tokens = self.execute_step(
                loop_step, user, recipe, execution, local_op,
                local_status, input_item_for_step, loop_count, session_id
            )

            if isinstance(result, str) and result == "Interrupted":
                return {"status": "interrupted", "outputs": iter_outputs,
                        "stepwise_status": local_status}, iter_tokens

            if result is not None:
                iter_outputs[step_num] = result
                local_op[step_num] = result
                iter_tokens += step_tokens

        return {"status": "success", "outputs": iter_outputs,
                "stepwise_status": local_status}, iter_tokens

    def execute_workflow(self, data, recipe, user, execution=None, start_step=None, op=None, agent_type=None, session_id=None):
        """Main workflow execution that handles both regular steps and loop control structures"""
        # Initialize op as empty dict if not provided (fixes mutable default argument issue)
        if op is None:
            op = {}
        
        # Generate session_id if not provided
        if session_id is None:
            session_id = str(uuid.uuid4())
        
        stepwise_status = []
        tokens_consumed = 0
        steps_to_skip = []
        status = 'Completed'
        
        recipe_name = recipe.name if recipe else "Unknown"

        # Initialize execution record
        if recipe:
            execution = self.execution_history(
                process="create", recipe=recipe, data=data
            )
        elif execution:
            execution.status = "In Progress"
            execution.save()

        user_access = UserAccess.objects.get(user=user)

        with langfuse.start_as_current_observation(
            as_type="span",
            name="WorkflowEngineExecute"
        ) as span:
            with propagate_attributes(
                session_id=session_id,
                user_id=user.username,
                metadata={
                    "recipe_name": recipe_name,
                    "recipe_id": recipe.id if recipe else None,
                    "execution_id": execution.id if execution else None,
                    "step_count": len(data.get("nodes", [])) if isinstance(data, dict) else 0
                }
            ):
                try:
                    print("-" * 50)
                    print(data["nodes"])
                    print("-" * 50)
                    # Process each step in the workflow
                    for steps in data["nodes"]:
                        step = steps["data"]

                        # Skip steps that are part of a loop (they'll be handled by process_loop)
                        if step["step"] in steps_to_skip:
                            continue

                        # Skip steps if resuming from a specific point
                        if start_step and step["step"] < start_step:
                            stepwise_status.append(
                                {"step": step["step"], "status": "success", "metainfo": {}}
                            )
                            continue
                        if step['type'] == 'for-loop-end':
                            continue

                        # Handle for-loop control structure
                        if step["type"] == 'for-loop-start':
                            steps_to_loop = step["loopingSteps"]
                            loop_step_number = step["step"]
                            steps_to_skip.extend(steps_to_loop)

                            loop_status, loop_tokens = self.process_loop(
                                data["nodes"], step, steps_to_loop, loop_step_number,
                                start_step, stepwise_status, user, recipe, execution, op, session_id
                            )

                            # Handle interruption in loop
                            if loop_status == "Interrupted":
                                status = "Interrupted"
                                break

                            tokens_consumed += loop_tokens
                            
                            # Save stepwise_status to database after loop completes for UI updates
                            if execution:
                                execution.stepwise_status = stepwise_status
                                execution.stepwise_op = op
                                execution.save()
                            
                            continue

                        # Process a regular step
                        result, step_tokens = self.execute_step(
                            step, user, recipe, execution, op, stepwise_status, None, None, session_id
                        )

                        # Handle interruption
                        if isinstance(result, str) and result == "Interrupted":
                            status = "Interrupted"
                            break

                        if result is not None:
                            # Store the result
                            op[step["step"]] = result
                            log_colored('info', '[WORKFLOW]',
                                    f"Stored output for step [bold]{step['step']}[/bold] in op dictionary")
                            tokens_consumed += step_tokens
                            
                            # Save stepwise_status to database after each step completes for UI updates
                            if execution:
                                execution.stepwise_status = stepwise_status
                                execution.stepwise_op = op
                                execution.save()

                    # Handle workflow completion
                    if recipe:
                        recipe.save()

                    # Record execution results
                    if execution:
                        self.execution_history(
                            process="record",
                            execution=execution,
                            status=status,
                            stepwise_status=stepwise_status,
                            op=op
                        )

                    # Update usage metrics
                    user_access.tokens_used += tokens_consumed
                    user_access.executions_used += 1
                    user_access.save()

                    span.update(
                        input={"data": data},
                        output={"success": True, "result": op}
                    )
                    langfuse.flush()
                    return {"success": True, "result": op}

                except Exception as e:
                    # Handle exceptions consistently
                    # Only append step status if step was defined (error occurred during step processing)
                    try:
                        stepwise_status.append({"step": step["step"], "status": "failed"})
                    except (NameError, UnboundLocalError):
                        # step wasn't defined yet - error occurred before loop started
                        stepwise_status.append({"step": 0, "status": "failed", "error": str(e)})
                    traceback_ = traceback.format_exc()

                    if recipe:
                        recipe.save()

                    if execution:
                        self.execution_history(
                            process="error",
                            execution=execution,
                            status='Failed',
                            error=e,
                            traceback_=traceback_,
                            stepwise_status=stepwise_status,
                            op=op
                        )

                    # Send notification on failure
                    if recipe:
                        link = self.send_secure_email(
                            user, flow_id=recipe.id, exec_id=execution.id
                        )

                        email_tool = SendEmailTool()
                        email_tool._run(
                            subject=f'Recipe {recipe.name} has encountered an error!',
                            body=link,
                            to_email=user.email
                        )
                    print(data)
                    # Update token usage even on failure
                    user_access.tokens_used += tokens_consumed
                    user_access.save()

                    span.update(
                        input={"data": data},
                        output={"success": False, "result": op, "error": str(e)},
                        level="ERROR"
                    )
                    langfuse.flush()
                    return {
                        "success": False,
                        "result": op,
                        "error": str(e),
                        "traceback": str(traceback_)
                    }


def condition_propogation(workflow):
    pass


# --------------------JUST A OPTIMISED CODE FOR THE WORKING CODDE PRESENT IN THE SERVICES----------------------
# -------------------NEED TO TEST THIS-------------------------------