from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_bytes
from django.db.models import Sum, Count
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.utils import OperationalError, InterfaceError
import django
import os
import sys

# Ensure the Django settings module is set above the below dependencies
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

import asyncio
import importlib
from prefect import get_client
import operator
from prefect import get_run_logger
from prefect.exceptions import MissingContextError
from prefect.logging.configuration import setup_logging
from administration.models import UserAccess, TokenUsage, Agent, CustomAgent, CustomSupervisorAgent, CustomSequentialAgent
from recipes.models import ExecutionHistory, ExecutionInterrupt
from prefect.futures import wait
from prefect import flow, task
from dataclasses import dataclass
import json
from typing import Dict, Any, List, Optional, Set, Tuple
from datetime import datetime, timedelta
import logging
import traceback
import re
import ast
import copy
from prefect.schedules import RRule
from config.settings import WORK_POOL_NAME,SERVER_WORK_DIR
from recipes.models import Recipe
from utils.common import normalize_spaces
import uuid


class _PrefectRunContextHandler(logging.Handler):
    """Forward records only when Prefect has an active flow/task context."""

    def __init__(self, delegate: logging.Handler):
        super().__init__(level=delegate.level)
        self.delegate = delegate

    def emit(self, record: logging.LogRecord) -> None:
        from prefect.context import get_run_context

        try:
            get_run_context()
        except MissingContextError:
            return
        self.delegate.handle(record)


def _configure_prefect_application_logging() -> None:
    """Upload ``hub.*`` records through Prefect's current run context."""
    prefect_extra_logger = logging.getLogger("prefect.extra")
    if not prefect_extra_logger.handlers:
        # A flow module can be imported before or after the worker configures
        # logging. Ensure the standard Prefect handlers exist in either case.
        setup_logging(incremental=False)

    hub_logger = logging.getLogger("hub")
    for handler in prefect_extra_logger.handlers:
        # Prefect may already have attached this handler through an environment
        # setting. Replace it with a context-aware proxy so normal Django
        # requests do not attempt to upload logs without a flow run id.
        if handler in hub_logger.handlers:
            hub_logger.removeHandler(handler)
        if not any(
            isinstance(existing, _PrefectRunContextHandler)
            and existing.delegate is handler
            for existing in hub_logger.handlers
        ):
            hub_logger.addHandler(_PrefectRunContextHandler(handler))


_configure_prefect_application_logging()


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
        relevant_completed = {
            step for step in self.completed_steps
            if step in self.steps
        }
        return len(relevant_completed) == len(self.steps)


class ParallelWorkflowEngine:
    taskName = "Default"

    def __init__(self):
        self._fallback_logger = logging.getLogger(__name__)

    @property
    def logger(self):
        """Use Prefect's API-backed logger while running in a flow or task."""
        try:
            return get_run_logger()
        except MissingContextError:
            return self._fallback_logger

    def extract_dependencies(self, text: str) -> Set[int]:
        """Extract step numbers from strings containing #n references"""
        if not text:
            return set()
        if not isinstance(text, str):
            return set()
        matches = re.findall(r'#(\d+)', text)
        return {int(match) for match in matches}

    def _extract_deps_from_input_vars(self, input_vars: Any) -> Set[int]:
        """Extract #n step references from a list of input_variable dicts (each with optional 'input' key)."""
        deps = set()
        if not input_vars or not isinstance(input_vars, list):
            return deps
        for var in input_vars:
            if not isinstance(var, dict):
                continue
            inp = var.get("input")
            if inp:
                deps.update(self.extract_dependencies(str(inp)))
        return deps

    def filter_step_data(self, source_data: Any, field_path: str, operator: str, value: Any) -> Any:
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
            self.logger.warning(f"Unknown filter operator: {operator}, returning original data")
            return source_data
        
        # Filter the array
        filtered_results = []
        for item in source_data:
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
                if op_func(field_value, value):
                    filtered_results.append(item)
            except (TypeError, ValueError) as e:
                self.logger.warning(f"Error comparing {field_value} {operator} {value}: {e}")
                continue
        
        return filtered_results

    def has_pending_loop_steps(self, data: Dict[str, List], graph: DependencyGraph) -> bool:
        """Check if there are any loop steps that are ready to be processed"""
        for node in data["nodes"]:
            step_data = node["data"]
            if step_data.get("type") == "for-loop-start":
                loop_step_num = step_data["step"]
                # Check if this loop step hasn't been completed yet
                if loop_step_num not in graph.completed_steps:
                    # Check if dependencies are satisfied
                    loop_deps = set()
                    # Check input_params for dependencies
                    for input_param in step_data.get("input_params", []):
                        ip = input_param.get("input", "")
                        if "#" in str(ip):
                            loop_deps.update(self.extract_dependencies(str(ip)))
                    # Also check edge-based dependencies
                    id_to_step: Dict[str, int] = {}
                    for n in data["nodes"]:
                        nid, d = n.get("id"), n.get("data") or {}
                        step = d.get("step") if isinstance(d, dict) else None
                        if nid is not None and step is not None:
                            id_to_step[str(nid)] = step
                    
                    # Check edges for dependencies
                    for e in data.get("edges") or []:
                        sid, tid = e.get("source"), e.get("target")
                        if sid is not None and tid is not None:
                            ts = id_to_step.get(str(tid))
                            if ts == loop_step_num:
                                ss = id_to_step.get(str(sid))
                                if ss is not None:
                                    loop_deps.add(ss)
                    
                    # Check if all dependencies are completed
                    if loop_deps.issubset(graph.completed_steps):
                        return True
        return False

    def build_dependency_graph(self, data: Dict[str, List]) -> DependencyGraph:
        """Build a graph of step dependencies from #n refs in config and from edges.
        Skips loop steps and their children - they are handled separately."""
        graph = DependencyGraph()

        # Identify loop steps and their children to exclude from normal dependency resolution
        loop_steps_to_skip = set()
        for node in data["nodes"]:
            step_data = node["data"]
            if step_data.get("type") == "for-loop-start":
                looping_steps = step_data.get("loopingSteps", [])
                loop_steps_to_skip.update(looping_steps)
                # Also skip the loop start step itself
                loop_steps_to_skip.add(step_data["step"])
            elif step_data.get("type") == "for-loop-end":
                # Skip loop end step
                loop_steps_to_skip.add(step_data["step"])

        # Build node id -> step number for edge-based deps
        id_to_step: Dict[str, int] = {}
        for n in data["nodes"]:
            nid, d = n.get("id"), n.get("data") or {}
            step = d.get("step") if isinstance(d, dict) else None
            if nid is not None and step is not None:
                id_to_step[str(nid)] = step

        # Edge-based dependencies: for each edge source->target, target depends on source
        edge_deps: Dict[int, Set[int]] = {}
        for e in data.get("edges") or []:
            sid, tid = e.get("source"), e.get("target")
            if sid is not None and tid is not None:
                ss, ts = id_to_step.get(str(sid)), id_to_step.get(str(tid))
                if ss is not None and ts is not None:
                    # Skip dependencies involving loop steps
                    if ss not in loop_steps_to_skip and ts not in loop_steps_to_skip:
                        edge_deps.setdefault(ts, set()).add(ss)

        for node in data["nodes"]:
            step_data = copy.deepcopy(node["data"])
            step_number = step_data["step"]
            
            # Skip loop steps and their children
            if step_number in loop_steps_to_skip:
                continue
            
            dependencies = set()

            # Check user input dependencies
            user_input = step_data.get("user_input")
            if user_input:
                dependencies.update(
                    self.extract_dependencies(user_input))

            # Check input param dependencies
            input_params = step_data.get("input_params", [])
            for input_param in input_params:
                if input_param.get("input"):
                    dependencies.update(
                        self.extract_dependencies(input_param["input"]))

            # Check filter conditions for dependencies
            for condition in step_data.get("conditions", []):
                # Check if this is a filter condition (has source_step)
                if condition.get("filter_type") == "data" and "source_step" in condition:
                    source_step = condition["source_step"]
                    if isinstance(source_step, int):
                        dependencies.add(source_step)

            # Check supervisor_config.input_variables and input_params (custom-supervisor)
            supervisor_config = step_data.get("supervisor_config") or {}
            if isinstance(supervisor_config, dict):
                deps_supervisor = self._extract_deps_from_input_vars(
                    supervisor_config.get("input_variables")
                )
                deps_supervisor.update(
                    self._extract_deps_from_input_vars(supervisor_config.get("input_params"))
                )
                dependencies.update(deps_supervisor)

            # Check workers_config[].input_variables (custom-supervisor workers)
            for worker in step_data.get("workers_config") or []:
                if isinstance(worker, dict):
                    dependencies.update(self._extract_deps_from_input_vars(worker.get("input_variables")))

            # Check nodes_config[].input_variables (custom-sequential)
            for node in step_data.get("nodes_config") or []:
                if isinstance(node, dict):
                    dependencies.update(self._extract_deps_from_input_vars(node.get("input_variables")))

            # Check step-level input_variables (custom-supervisor, custom-sequential)
            step_input_vars = step_data.get("input_variables")
            if isinstance(step_input_vars, str):
                try:
                    step_input_vars = json.loads(step_input_vars)
                except (json.JSONDecodeError, ValueError):
                    step_input_vars = []
            dependencies.update(self._extract_deps_from_input_vars(step_input_vars))

            # Apply edge-based dependencies (from workflow graph: source->target means target depends on source)
            dependencies.update(edge_deps.get(step_number, set()))

            graph.add_step(step_number, dependencies, step_data)

            # If the current node has an interrupt flag, stop processing additional nodes
            if step_data.get("interrupt", False):
                break

        return graph

    def persist_interrupt_snapshot(self, execution: Optional[ExecutionHistory], db_used: str) -> None:
        """
        Persist the current workflow outputs so an interrupted run can be resumed.
        """
        if not execution:
            return

        try:
            execution.refresh_from_db()
        except Exception:
            try:
                execution = ExecutionHistory.objects.using(db_used).get(id=execution.id)
            except ExecutionHistory.DoesNotExist:
                self.logger.warning("Execution %s not found while saving interrupt snapshot", execution.id)
                return

        output_snapshot = execution.stepwise_op or {}
        if not isinstance(output_snapshot, dict):
            # legacy rows might still store a list
            output_snapshot = {}

        ExecutionInterrupt.objects.using(db_used).update_or_create(
            exec_history=execution,
            defaults={'output': output_snapshot}
        )

    def process_loop(self, data_nodes: List[Dict], step_data: Dict, steps_to_loop: List[int], 
                     loop_step_number: int, start_step: Optional[int], stepwise_status: List[Dict],
                     user_id: int, recipe_id: Optional[int], execution_id: Optional[int], 
                     db_used: str) -> Tuple[Optional[str], int]:
        """
        Process a loop with multiple iterations over input data.
        Adapted for Prefect's database-backed execution history.
        
        Returns:
            Tuple of (interrupt_status, tokens_consumed)
        """
        logger = self.logger
        tokens_consumed = 0

        # Extract data for loop execution
        step_data_list = [s["data"] for s in data_nodes if s["data"]["step"] in steps_to_loop]
        nested_steps_to_skip = set()
        input_params = step_data.get("input_params", [])
        
        logger.info(f"[LOOP {loop_step_number}] Starting loop processing with {len(step_data_list)} steps to loop")

        # Create a copy of the input parameters to avoid modifying the original
        input_params_copy = copy.deepcopy(input_params)

        # Get execution history to read stepwise_op
        execution = ExecutionHistory.objects.using(db_used).get(id=execution_id) if execution_id else None
        if not execution:
            raise Exception("Execution history not found for loop processing")
        
        # Refresh to get latest stepwise_op
        execution.refresh_from_db()
        stepwise_op = execution.stepwise_op or {}

        # Process input parameters and replace # references (use replace_output so filtered data is used when applicable)
        for input_param in input_params_copy:
            if "input" in input_param and input_param["input"] and "#" in str(input_param["input"]):
                # Match services.py: pass input directly (no normalize_spaces in loop); use field_type or type fallback
                ip = input_param["input"]
                field_type = input_param.get("field_type") or input_param.get("type", "text")
                
                # IMPORTANT: For Python code (contains escape sequences like \n), 
                # handle escape sequences BEFORE replace_output substitution.
                original_input = str(ip)
                if '\n' in original_input or '\t' in original_input or r'\n' in original_input or r'\t' in original_input:
                    # This is likely Python code - unescape to convert string representations
                    ip = original_input
                    ip = ip.replace('\xa0', ' ')
                    ip = ip.replace(r'\n', '\n').replace(r'\t', '\t').replace(r'\r', '\r')
                    ip = ip.replace(r'\"', '"').replace(r"\'", "'")
                else:
                    ip = original_input.replace(r'\n', '\n').replace(r'\t', '\t').replace(r'\r', '\r')
                    ip = ip.replace(r'\"', '"').replace(r"\'", "'")
                
                input_param["input"] = self.replace_output(
                    ip,
                    execution,
                    field_type,
                    db_used,
                    current_step=loop_step_number
                )

        # Extract input data from the "data" parameter
        try:
            input_data_raw = next(p["input"] for p in input_params_copy if p["name"] == "data")
        except StopIteration:
            logger.error(f"[LOOP {loop_step_number}] No 'data' parameter found in input_params")
            raise Exception("Loop requires a 'data' input parameter")

        # Handle different data formats
        if isinstance(input_data_raw, (list, dict)):
            input_data = input_data_raw
        elif isinstance(input_data_raw, str):
            try:
                input_data = json.loads(input_data_raw)
            except (json.JSONDecodeError, ValueError):
                try:
                    input_data = ast.literal_eval(input_data_raw)
                except (ValueError, SyntaxError):
                    input_data = [input_data_raw]
        else:
            input_data = [input_data_raw]

        # Extract list from nested structures (e.g., {'records': [...]}) - match services.py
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
            input_data = [input_data]

        # Parse JSON strings within the list
        parsed_input_data = []
        for item in input_data:
            if isinstance(item, str):
                item_stripped = item.strip()
                if item_stripped.startswith('[') or item_stripped.startswith('{'):
                    try:
                        parsed_item = json.loads(item)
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

        logger.info(f"[LOOP {loop_step_number}] Extracted {len(input_data)} items to process in loop")

        # Storage for outputs from each iteration
        step_wise_loop_output = {}
        step_wise_loop_metainfo = {}  # Track metainfo for each loop step
        step_wise_loop_tokens = {}  # Track aggregated tokens for each loop step
        step_wise_loop_cost = {}  # Track aggregated cost for each loop step

        # ------------------------------------------------------------------
        # Parallel execution switch, read straight off the for-loop-start node.
        #   "parallel": true/false            -> run iterations concurrently
        #   "batch_size": <int>                -> how many iterations run at once
        # ------------------------------------------------------------------
        run_parallel = bool(step_data.get("parallel", False))
        try:
            batch_size = max(1, int(step_data.get("batch_size", 5)))
        except (TypeError, ValueError):
            batch_size = 5

        # Human-in-the-loop (interrupt) steps pause the flow and email a resume
        # link tied to the REAL execution row. Parallel iterations run against
        # private "shadow" execution rows (see _make_shadow_execution), so an
        # interrupt inside a parallel loop can't be resumed correctly. Force
        # this loop back to sequential mode if that's the case.
        has_interrupt_step = any(s.get("interrupt", False) for s in step_data_list)
        if run_parallel and has_interrupt_step:
            logger.warning(
                f"[LOOP {loop_step_number}] 'parallel' is true but a step inside "
                f"this loop has interrupt=true, which needs the real execution "
                f"row to resume correctly. Running this loop sequentially instead."
            )
            run_parallel = False

        def merge_iteration_result(loop_count: int, iter_result: Dict[str, Any]):
            """Fold one iteration's isolated results into the loop-wide totals."""
            nonlocal tokens_consumed
            for step_num, output in iter_result["outputs"].items():
                if step_num not in step_wise_loop_output:
                    step_wise_loop_output[step_num] = {}
                    step_wise_loop_tokens[step_num] = 0
                    step_wise_loop_cost[step_num] = 0.0
                step_wise_loop_output[step_num][loop_count] = output
                meta = iter_result["metainfo"].get(step_num, {})
                step_wise_loop_tokens[step_num] += meta.get("total_tokens", 0)
                step_wise_loop_cost[step_num] += meta.get("total_cost", 0.0)
                if meta:
                    step_wise_loop_metainfo[step_num] = meta.copy()
            stepwise_status.extend(iter_result["stepwise_status"])
            tokens_consumed += iter_result["tokens"]

        loop_count = 0

        if not run_parallel:
            # ----- sequential: unchanged behaviour, one item at a time -----
            for input_item in input_data:
                loop_count += 1

                if isinstance(input_item, (dict, list)):
                    input_item_str = json.dumps(input_item)
                else:
                    input_item_str = str(input_item)

                # Store the loop input in stepwise_op so it can be referenced
                with transaction.atomic(using=db_used):
                    locked_execution = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution.id)
                    stepwise_op = locked_execution.stepwise_op or {}
                    stepwise_op[str(loop_step_number)] = input_item_str
                    locked_execution.stepwise_op = stepwise_op
                    locked_execution.save(using=db_used)

                input_item_for_step = input_item if isinstance(input_item, (dict, list)) else input_item_str

                iter_result = self._process_loop_iteration(
                    data_nodes=data_nodes,
                    step_data_list=step_data_list,
                    nested_steps_to_skip=nested_steps_to_skip,
                    loop_step_number=loop_step_number,
                    start_step=start_step,
                    user_id=user_id,
                    recipe_id=recipe_id,
                    db_used=db_used,
                    iter_execution_id=execution_id,
                    input_item_for_step=input_item_for_step,
                    loop_count=loop_count,
                )

                if iter_result["status"] == "interrupted":
                    return "Interrupted", tokens_consumed

                merge_iteration_result(loop_count, iter_result)

        else:
            # ----- parallel: N iterations at a time, each on its own -----
            # ----- isolated "shadow" execution row so #N references   -----
            # ----- inside the loop can't cross-contaminate.           -----
            items = list(enumerate(input_data, start=1))  # [(loop_count, input_item), ...]
            interrupted = False

            for batch_start in range(0, len(items), batch_size):
                batch = items[batch_start: batch_start + batch_size]
                submitted = []  # (loop_count, shadow_id, future)

                for batch_loop_count, input_item in batch:
                    if isinstance(input_item, (dict, list)):
                        input_item_str = json.dumps(input_item)
                    else:
                        input_item_str = str(input_item)
                    input_item_for_step = input_item if isinstance(input_item, (dict, list)) else input_item_str

                    shadow = self._make_shadow_execution(execution, db_used)
                    shadow_op = shadow.stepwise_op or {}
                    shadow_op[str(loop_step_number)] = input_item_str
                    shadow.stepwise_op = shadow_op
                    shadow.save(using=db_used)

                    def named_iteration(*args, **kwargs):
                        return self._process_loop_iteration(*args, **kwargs)
                    named_iteration.__name__ = f"loop_{loop_step_number}_iter_{batch_loop_count}"

                    dynamic_iter_task = task(
                        task_run_name=f"loop_{loop_step_number}_iter_{batch_loop_count}_{datetime.now().timestamp()}",
                        log_prints=True,
                        retries=1,
                    )(named_iteration)

                    future = dynamic_iter_task.submit(
                        data_nodes=data_nodes,
                        step_data_list=step_data_list,
                        nested_steps_to_skip=nested_steps_to_skip,
                        loop_step_number=loop_step_number,
                        start_step=start_step,
                        user_id=user_id,
                        recipe_id=recipe_id,
                        db_used=db_used,
                        iter_execution_id=shadow.id,
                        input_item_for_step=input_item_for_step,
                        loop_count=batch_loop_count,
                    )
                    submitted.append((batch_loop_count, shadow.id, future))

                # Wait for the whole batch before starting the next one
                wait([f for _, _, f in submitted])

                for batch_loop_count, shadow_id, future in submitted:
                    try:
                        iter_result = future.result()
                    except Exception as e:
                        logger.error(
                            f"[LOOP {loop_step_number}] parallel iteration {batch_loop_count} failed: {e}"
                        )
                        self._cleanup_shadow_execution(shadow_id, db_used)
                        raise

                    if iter_result["status"] == "interrupted":
                        interrupted = True

                    merge_iteration_result(batch_loop_count, iter_result)
                    self._cleanup_shadow_execution(shadow_id, db_used)

                if interrupted:
                    return "Interrupted", tokens_consumed

            loop_count = len(items)

        # Process all loop outputs after iterations are complete
        logger.info(f"[LOOP {loop_step_number}] Processing aggregated outputs from {len(step_wise_loop_output)} steps")
        
        with transaction.atomic(using=db_used):
            locked_execution = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution.id)
            stepwise_op = locked_execution.stepwise_op or {}
            
            for step_number in step_wise_loop_output:
                if step_wise_loop_output[step_number]:
                    # Store aggregated outputs as a JSON string (list of all iteration results)
                    if isinstance(step_wise_loop_output[step_number], dict):
                        # Convert dictionary of iterations to a list
                        consolidated_list = list(step_wise_loop_output[step_number].values())
                        
                        # Parse any JSON strings in the list to avoid double encoding
                        parsed_list = []
                        for item in consolidated_list:
                            if isinstance(item, str):
                                # Try to parse if it's a JSON string, otherwise keep as-is
                                try:
                                    parsed_item = json.loads(item)
                                    parsed_list.append(parsed_item)
                                except (json.JSONDecodeError, ValueError):
                                    # Not a JSON string, keep as-is
                                    parsed_list.append(item)
                            else:
                                parsed_list.append(item)
                        
                        # Store as JSON string (single encoding)
                        stepwise_op[str(step_number)] = json.dumps(parsed_list) if parsed_list else ""
                    else:
                        # If it's already a list or other type, convert to JSON string
                        stepwise_op[str(step_number)] = json.dumps(step_wise_loop_output[step_number]) if step_wise_loop_output[step_number] else ""

            # Set the final output of the loop step to be the consolidated output of the last step in the loop
            if steps_to_loop:
                last_loop_step = steps_to_loop[-1]
                if last_loop_step in step_wise_loop_output:
                    last_iter_outputs = step_wise_loop_output[last_loop_step]
                    if last_iter_outputs:
                        # Get all outputs from all iterations as a consolidated list
                        raw_list = list(last_iter_outputs.values())
                        
                        # Parse any JSON strings in the list to avoid double encoding
                        parsed_list = []
                        for item in raw_list:
                            if isinstance(item, str):
                                # Try to parse if it's a JSON string, otherwise keep as-is
                                try:
                                    parsed_item = json.loads(item)
                                    parsed_list.append(parsed_item)
                                except (json.JSONDecodeError, ValueError):
                                    # Not a JSON string, keep as-is
                                    parsed_list.append(item)
                            else:
                                parsed_list.append(item)
                        
                        # Store as JSON string (single encoding)
                        consolidated_json = json.dumps(parsed_list) if parsed_list else ""
                        stepwise_op[str(loop_step_number + 1)] = consolidated_json
                        # Also set the loop start step output to the consolidated list
                        stepwise_op[str(loop_step_number)] = consolidated_json
                    else:
                        stepwise_op[str(loop_step_number)] = stepwise_op.get(str(last_loop_step), "")
                        stepwise_op[str(loop_step_number + 1)] = stepwise_op.get(str(last_loop_step), "")
                else:
                    # Fallback if last_loop_step not in step_wise_loop_output
                    stepwise_op[str(loop_step_number)] = stepwise_op.get(str(last_loop_step), "")
                    stepwise_op[str(loop_step_number + 1)] = stepwise_op.get(str(last_loop_step), "")

            # Add status entries for for-loop-start and for-loop-end steps (match services.py)
            stepwise_status.append({
                "step": loop_step_number,
                "status": "success",
                "metainfo": {"loop_completed": True, "tokens": tokens_consumed}
            })
            
            # Add status for each step that ran inside the loop
            # This ensures steps inside loops (like step 4) appear in stepwise_status
            for step_num in steps_to_loop:
                if step_num in step_wise_loop_output and step_wise_loop_output[step_num]:
                    # Get metainfo from the last iteration for this step
                    step_metainfo = step_wise_loop_metainfo.get(step_num, {}).copy()
                    
                    # Replace tokens and cost with aggregated values across all iterations
                    aggregated_tokens = step_wise_loop_tokens.get(step_num, 0)
                    aggregated_cost = step_wise_loop_cost.get(step_num, 0.0)
                    
                    # Update metainfo with aggregated tokens/cost and loop context
                    step_metainfo.update({
                        "loop_step": True,
                        "iterations": len(step_wise_loop_output[step_num]),
                        "loop_step_number": loop_step_number,
                        "total_tokens": aggregated_tokens,
                        "total_cost": aggregated_cost
                    })
                    
                    # Keep prompt_tokens and completion_tokens from last iteration if available
                    # (These are per-iteration values, not aggregated)
                    
                    stepwise_status.append({
                        "step": step_num,
                        "status": "success",
                        "metainfo": step_metainfo
                    })
                    logger.info(f"Added status for loop step {step_num} with {len(step_wise_loop_output[step_num])} iterations, "
                              f"aggregated tokens: {aggregated_tokens}, aggregated cost: {aggregated_cost}")
            
            # Add status for for-loop-end step (loop_step_number + 1)
            stepwise_status.append({
                "step": loop_step_number + 1,
                "status": "success",
                "metainfo": {"loop_end_completed": True}
            })

            locked_execution.stepwise_op = stepwise_op
            locked_execution.stepwise_status = stepwise_status
            locked_execution.save(using=db_used)

        logger.info(f"[LOOP {loop_step_number}] Loop processing completed. Tokens consumed: {tokens_consumed}")
        return None, tokens_consumed

    def _process_loop_iteration(self, data_nodes: List[Dict], step_data_list: List[Dict],
                                 nested_steps_to_skip: Set[int], loop_step_number: int,
                                 start_step: Optional[int], user_id: int, recipe_id: Optional[int],
                                 db_used: str, iter_execution_id: int, input_item_for_step: Any,
                                 loop_count: int) -> Dict[str, Any]:
        """
        Run every step that belongs to ONE loop iteration, sequentially, against
        `iter_execution_id`. process_step always reads/writes stepwise_op on the
        execution row identified by execution_id, so as long as each parallel
        iteration is given its OWN row (a "shadow" ExecutionHistory - see
        _make_shadow_execution), #N references made by a later step inside the
        loop to an earlier step of the SAME iteration resolve correctly, even
        while other iterations are running concurrently against their own rows.

        In sequential mode this is called with iter_execution_id=the real
        execution_id, which reproduces the original behaviour exactly.

        Returns a dict: {status, outputs, metainfo, tokens, stepwise_status}
        """
        logger = self.logger
        iter_tokens = 0
        iter_outputs: Dict[int, Any] = {}
        iter_metainfo: Dict[int, Any] = {}
        local_status: List[Dict] = []
        local_skip = set(nested_steps_to_skip)

        for loop_step_data in step_data_list:
            loop_step_num = loop_step_data["step"]

            if loop_step_num in local_skip:
                continue

            # Skip steps if resuming from a specific step
            if start_step and loop_step_num < start_step:
                local_status.append({
                    "step": f"{loop_step_num}.{loop_count}",
                    "status": "success",
                    "metainfo": {}
                })
                continue

            try:
                if loop_step_data.get("type") == "for-loop-end":
                    continue

                if loop_step_data.get("type") == "for-loop-start":
                    nested_steps = loop_step_data.get("loopingSteps", [])
                    nested_end_step = loop_step_data.get("endNodeId")
                    if nested_end_step is not None:
                        try:
                            local_skip.add(int(nested_end_step))
                        except (TypeError, ValueError):
                            pass
                    local_skip.update(nested_steps)

                    # A nested loop inherits this iteration's isolated execution
                    # row, and reads its own "parallel"/"batch_size" fields off
                    # loop_step_data, so nested loops can be parallel too.
                    nested_status, nested_tokens = self.process_loop(
                        data_nodes=data_nodes,
                        step_data=loop_step_data,
                        steps_to_loop=nested_steps,
                        loop_step_number=loop_step_num,
                        start_step=start_step,
                        stepwise_status=local_status,
                        user_id=user_id,
                        recipe_id=recipe_id,
                        execution_id=iter_execution_id,
                        db_used=db_used,
                    )

                    if nested_status == "Interrupted":
                        return {
                            "status": "interrupted", "outputs": iter_outputs,
                            "metainfo": iter_metainfo, "tokens": iter_tokens,
                            "stepwise_status": local_status,
                        }

                    iter_tokens += nested_tokens

                    if nested_steps:
                        nested_last_step = nested_steps[-1]
                        shadow = ExecutionHistory.objects.using(db_used).get(id=iter_execution_id)
                        nested_output = (shadow.stepwise_op or {}).get(str(nested_last_step))
                        if nested_output is not None:
                            iter_outputs[nested_last_step] = nested_output
                            iter_metainfo[nested_last_step] = {
                                "loop_step": True,
                                "nested_loop": True,
                            }
                    continue

                # Create Step object for process_step
                loop_step = Step(
                    step_number=loop_step_num,
                    dependencies=set(),  # Loop steps don't have dependencies within the loop
                    data=loop_step_data
                )

                # Create a Prefect task for this loop step so it shows up in the UI
                unique_task_id = f"loop_{loop_step_number}_iter_{loop_count}_step_{loop_step_num}_{datetime.now().timestamp()}"
                task_display_name = f"{loop_step_data.get('name', 'Step')} (Loop {loop_step_number}, Iter {loop_count})"

                def named_process_step(*args, **kwargs):
                    task_logger = get_run_logger()
                    task_logger.info(f"Executing loop task: {task_display_name}")
                    return self.process_step(*args, **kwargs)

                named_process_step.__name__ = f"loop_{loop_step_number}_iter_{loop_count}_step_{loop_step_num}"
                dynamic_task = task(
                    task_run_name=unique_task_id,
                    log_prints=True,
                    retries=3,
                    retry_delay_seconds=[30, 60, 120],
                )(named_process_step)

                # Submit the step task and wait for it: steps within ONE
                # iteration always run sequentially (they may depend on each
                # other via #N); only iterations run in parallel.
                future = dynamic_task.submit(
                    step=loop_step,
                    db_used=db_used,
                    user_id=user_id,
                    recipe_id=recipe_id,
                    execution_id=iter_execution_id,
                    stepwise_status=local_status,
                    task_name=unique_task_id,
                    step_number=loop_step_num,
                    input_item=input_item_for_step,
                    loop_count=loop_count
                )
                result = future.result()

                if result.get("status") == "interrupted":
                    return {
                        "status": "interrupted", "outputs": iter_outputs,
                        "metainfo": iter_metainfo, "tokens": iter_tokens,
                        "stepwise_status": local_status,
                    }

                if result.get("status") == "success":
                    output = result.get("output")
                    iter_outputs[loop_step_num] = output

                    result_metainfo = result.get("metainfo", {})
                    iter_metainfo[loop_step_num] = result_metainfo.copy()
                    iter_tokens += result_metainfo.get("total_tokens", 0)

                    # process_step already persisted this output onto the row
                    # identified by iter_execution_id; re-write it defensively
                    # to match the original engine's behaviour.
                    with transaction.atomic(using=db_used):
                        shadow = ExecutionHistory.objects.using(db_used).select_for_update().get(id=iter_execution_id)
                        shadow_op = shadow.stepwise_op or {}
                        shadow_op[str(loop_step_num)] = output
                        shadow.stepwise_op = shadow_op
                        shadow.save(using=db_used)

            except Exception as e:
                logger.error(f"[LOOP {loop_step_number}] Error in iteration {loop_count}, step {loop_step_num}: {e}")
                raise e

        return {
            "status": "success", "outputs": iter_outputs, "metainfo": iter_metainfo,
            "tokens": iter_tokens, "stepwise_status": local_status,
        }

    def _make_shadow_execution(self, execution, db_used: str):
        """
        Create a private, throwaway ExecutionHistory row seeded with a snapshot
        of `execution`'s current stepwise_op. Used to isolate one parallel loop
        iteration from all the others so a concurrently-running sibling
        iteration can never overwrite this iteration's #N step references.
        """
        execution.refresh_from_db()
        return ExecutionHistory.objects.using(db_used).create(
            recipe=execution.recipe,
            status="In Progress",
            error="",
            recipe_data=execution.recipe_data,
            stepwise_status=[],
            stepwise_op=copy.deepcopy(execution.stepwise_op or {}),
        )

    def _cleanup_shadow_execution(self, shadow_id: int, db_used: str):
        """Best-effort delete of a shadow execution row once its results are merged in."""
        try:
            ExecutionHistory.objects.using(db_used).filter(id=shadow_id).delete()
        except Exception as e:
            self.logger.warning(f"Could not clean up shadow execution {shadow_id}: {e}")

    @task(retries=3, retry_delay_seconds=[30, 60, 120], log_prints=True)
    def send_secure_email(self, user, flow_id: int, exec_id: int) -> str:
        """Generate secure email link for workflow interrupts"""
        token = default_token_generator.make_token(user)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        secure_link = f"https://agent5i.c5ailabs.com/recipe/inactive/flowhistory/{flow_id}/{exec_id}"
        return (
            f"Your input is needed to proceed with the recipe. Please click below:\n\n"
            f"{secure_link}\n\n"
            "Thank you for your prompt attention to this matter.\n\n"
        )

    def get_filtered_output(self, exec_history, source_step: int, current_step: int, db_used: str) -> Optional[Any]:
        """
        Get filtered output for a source step if current step has a filter condition for it.
        
        Args:
            exec_history: ExecutionHistory object
            source_step: Step number whose output we're looking for
            current_step: Current step number (to check for filter conditions)
            db_used: Database name
            
        Returns:
            Filtered data if filter exists, None otherwise
        """
        if not exec_history:
            return None
        
        try:
            history = ExecutionHistory.objects.using(db_used).get(id=exec_history.id)
            stepwise_op = history.stepwise_op or {}
            
            # Check if filtered version exists for current step
            filtered_key = f"{current_step}_filtered_{source_step}"
            if filtered_key in stepwise_op:
                return stepwise_op[filtered_key]
        except Exception:
            pass
        
        return None

    @task(retries=3, retry_delay_seconds=[30, 60, 120], log_prints=True)
    def replace_output(self, ip: str, exec_history, field_type: str, db_used, current_step: Optional[int] = None):
        """
        Replace output placeholders with actual values.
        Supports:
        - #N: Replace with entire output from step N
        - #N.field: Replace with specific field from step N's output dict
        - #N.nested.field: Replace with nested field from step N's output dict
        If current_step is provided and filtered data exists, use filtered data instead of original.
        """
        if not exec_history:
            return ip if field_type != 'json' else {}

        # ensure we always fetch fresh history from DB (workers may update it)
        history = ExecutionHistory.objects.using(db_used).get(id=exec_history.id)
        stepwise_op = history.stepwise_op or {}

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

        def get_step_output(op_index):
            """Get output from step, checking filtered data first if current_step is provided."""
            if current_step is not None:
                filtered_data = self.get_filtered_output(exec_history, op_index, current_step, db_used)
                if filtered_data is not None:
                    if isinstance(filtered_data, str):
                        try:
                            return json.loads(filtered_data)
                        except (json.JSONDecodeError, ValueError):
                            return filtered_data
                    return filtered_data
            original_data = stepwise_op.get(str(op_index))
            if original_data is None:
                return None
            if isinstance(original_data, str):
                try:
                    return json.loads(original_data)
                except (json.JSONDecodeError, ValueError):
                    return original_data
            return original_data

        def normalize_file_reference(value):
            """Normalize common file output formats into a plain path string."""
            if isinstance(value, dict):
                candidate = value.get("file_path") or value.get("path") or value.get("message")
                if candidate is not None:
                    value = candidate

            if isinstance(value, str):
                cleaned = value.strip().strip('"').strip("'")
                prefixes = (
                    "File downloaded to ",
                    "Downloaded to ",
                    "Saved to ",
                )
                for prefix in prefixes:
                    if cleaned.startswith(prefix):
                        cleaned = cleaned[len(prefix):].strip()
                        break
                return cleaned
            return value

        if field_type == "json":
            # Check if input is #N.field pattern
            field_match = re.match(r"#(\d+)\.(.+)", ip)
            if field_match:
                op_index = int(field_match.group(1))
                field_path = field_match.group(2)
                step_output = get_step_output(op_index)
                if step_output is None:
                    return ip
                field_value = get_field_value(step_output, field_path)
                if field_value is None:
                    return ip
                return field_value
            # Handle #N pattern (entire output)
            try:
                op_index = int(ip.replace("#", ""))
            except ValueError:
                return ip
            step_output = get_step_output(op_index)
            if step_output is None:
                return ip
            return step_output

        if field_type == "file":
            field_match = re.match(r"#(\d+)\.(.+)", ip)
            if field_match:
                op_index = int(field_match.group(1))
                field_path = field_match.group(2)
                step_output = get_step_output(op_index)
                if step_output is None:
                    return ip
                field_value = get_field_value(step_output, field_path)
                if field_value is None:
                    return ip
                normalized = normalize_file_reference(field_value)
                return str(normalized) if normalized is not None else ip

            if re.fullmatch(r"#\d+", ip.strip()):
                op_index = int(ip.replace("#", ""))
                step_output = get_step_output(op_index)
                if step_output is None:
                    import logging as _logging
                    _logging.getLogger(__name__).warning(
                        "replace_output: step %s output not found in stepwise_op "
                        "(keys=%s, current_step=%s). Returning raw reference %r",
                        op_index, list(stepwise_op.keys()), current_step, ip,
                    )
                    return ip
                normalized = normalize_file_reference(step_output)
                return str(normalized) if normalized is not None else ip

        # Handle #input special case (for loops - handled by caller when in loop)
        if "#input" in ip:
            return ip

        # Handle #N.field patterns in text strings
        def replace_field_reference(match):
            full_match = match.group(0)
            op_index = int(match.group(1))
            field_path = match.group(2)
            step_output = get_step_output(op_index)
            if step_output is None:
                return full_match
            field_value = get_field_value(step_output, field_path)
            if field_value is None:
                return full_match
            if isinstance(field_value, (dict, list)):
                return json.dumps(field_value)
            return str(field_value)

        ip = re.sub(r"#(\d+)\.([\w.]+)", replace_field_reference, ip)

        # Then handle remaining #N patterns (without field access)
        ip_list = re.split(r"(#\d+)", ip)
        for index, ip_split in enumerate(ip_list):
            if "#" in ip_split:
                if ip_split == "#input":
                    continue
                try:
                    op_index = int(ip_split.replace("#", ""))
                except ValueError:
                    continue
                step_output = get_step_output(op_index)
                if step_output is not None:
                    if isinstance(step_output, (dict, list)):
                        ip_list[index] = json.dumps(step_output)
                    else:
                        ip_list[index] = str(step_output)
                # If step output not found, leave the # reference as-is (match services.py)
        return ''.join(ip_list)

    @task(retries=3, retry_delay_seconds=[30, 60, 120], log_prints=True)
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
            
            # Wrap in transaction for select_for_update
            with transaction.atomic(using=db_used):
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
                    # Ensure we're using the provided stepwise_status which includes all completed steps
                    # This is critical for the last step (e.g., step 5) to be properly saved
                    execution.stepwise_status = provided_stepwise_status
                    self.logger.info(f"Updated stepwise_status with {len(provided_stepwise_status)} entries. Last step: {provided_stepwise_status[-1] if provided_stepwise_status else 'None'}")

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
            
            # Wrap in transaction for select_for_update
            with transaction.atomic(using=db_used):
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
                     task_name: str = "unnamed", step_number: int = 0,
                     input_item: Optional[Any] = None, loop_count: Optional[int] = None) -> Dict[str, Any]:
        """Process a single workflow step - will be picked up by available workers"""
        step_data = step.data if step and getattr(step, "data", None) else {}
        attempt = 1
        try:
            from django.db import close_old_connections
            close_old_connections()
            logger = get_run_logger()

            def fetch_with_db_retry(fetch_fn, label: str, retries: int = 2):
                """Retry transient DB connection failures by resetting stale connections."""
                last_error = None
                for attempt_num in range(retries + 1):
                    try:
                        return fetch_fn()
                    except (OperationalError, InterfaceError) as db_err:
                        last_error = db_err
                        if attempt_num >= retries:
                            break
                        self.logger.warning(
                            "Transient DB error while fetching %s (attempt %s/%s): %s",
                            label,
                            attempt_num + 1,
                            retries + 1,
                            str(db_err),
                        )
                        close_old_connections()
                raise last_error

            from prefect.context import get_run_context
            try:
                ctx = get_run_context()
                attempt = ctx.task_run.run_count if ctx and hasattr(ctx, 'task_run') else 1
            except Exception:
                attempt = 1
            if attempt > 1:
                logger.info(
                    "Retrying workflow step %s (%s), attempt %s, loop iteration %s",
                    step_number, task_name, attempt, loop_count,
                )
            else:
                logger.info(
                    "Starting workflow step %s (%s), loop iteration %s",
                    step_number, task_name, loop_count,
                )

            from recipes.models import Recipe  # Import here to avoid circular imports

            user = fetch_with_db_retry(
                lambda: User.objects.using(db_used).get(id=user_id),
                label=f"user:{user_id}",
            )
            recipe = fetch_with_db_retry(
                lambda: Recipe.objects.using(db_used).get(id=recipe_id),
                label=f"recipe:{recipe_id}",
            ) if recipe_id else None
            execution = fetch_with_db_retry(
                lambda: ExecutionHistory.objects.using(db_used).get(id=execution_id),
                label=f"execution:{execution_id}",
            ) if execution_id else None
            if execution is not None and recipe is None:
                recipe = execution.recipe
            # TODO create execution history here if it doesnt exsist

            step_data = step.data

            agent_name = step_data["name"]
            logger.info(
                "Preparing %s '%s' for workflow step %s",
                step_data.get("type", "unknown"), agent_name, step_number,
            )

            # Process filter conditions first (before boolean conditions)
            filter_conditions = []
            boolean_conditions = []
            
            for condition in step_data.get("conditions", []):
                if condition.get("filter_type") == "data" and "source_step" in condition:
                    filter_conditions.append(condition)
                else:
                    boolean_conditions.append(condition)
            
            # Process filter conditions and store filtered data
            if filter_conditions and execution:
                try:
                    with transaction.atomic(using=db_used):
                        # Lock and merge into the freshest row state to avoid
                        # lost updates when concurrent steps write stepwise_op.
                        locked_execution = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution.id)
                        stepwise_op = locked_execution.stepwise_op or {}

                        for filter_condition in filter_conditions:
                            source_step = filter_condition.get("source_step")
                            field_path = filter_condition.get("field", "")
                            operator = filter_condition.get("operator", "==")
                            value = filter_condition.get("value")

                            if source_step is None:
                                logger.warning(f"Filter condition missing source_step in step {step_number}")
                                continue

                            # Get source step output
                            source_output = stepwise_op.get(str(source_step))
                            if source_output is None:
                                logger.warning(f"Source step {source_step} output not found for filtering in step {step_number}")
                                continue

                            # Ensure source_output is parsed if it's a string
                            if isinstance(source_output, str):
                                try:
                                    source_output = json.loads(source_output)
                                except (json.JSONDecodeError, ValueError):
                                    logger.warning(f"Source step {source_step} output is not valid JSON, cannot filter")
                                    continue

                            # Filter the data
                            filtered_data = self.filter_step_data(
                                source_output, field_path, operator, value
                            )

                            # Store filtered data with key: "{current_step}_filtered_{source_step}"
                            filtered_key = f"{step_number}_filtered_{source_step}"
                            stepwise_op[filtered_key] = filtered_data

                            logger.info(
                                f"Step {step_number}: Filtered step {source_step} data "
                                f"(field={field_path}, operator={operator}, value={value}) "
                                f"→ {len(filtered_data) if isinstance(filtered_data, list) else 1} items"
                            )

                        locked_execution.stepwise_op = stepwise_op
                        locked_execution.save(using=db_used)
                except Exception as e:
                    logger.error(f"Error processing filter conditions in step {step_number}: {e}")
                    # Continue execution even if filtering fails

            # Process boolean conditions (skip step if condition fails)
            final_condition = True

            for condition in boolean_conditions:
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
                step_id = f"{step_number}.{loop_count}" if loop_count else step_number
                logger.info(
                    "Skipped workflow step %s, loop iteration %s: condition not met",
                    step_number, loop_count,
                )
                return {
                    "step": step_id,
                    "status": "skipped",
                    "metainfo": {"reason": "Condition not met"}
                }

            # Handle interrupts
            if step_data.get("interrupt", False):
                if not recipe or not execution:
                    raise RuntimeError(
                        f"Step {step_number} has interrupt=true but recipe or execution is missing "
                        f"(recipe_id={recipe_id}, execution_id={execution_id})."
                    )
                link = self.send_secure_email(
                    user, flow_id=recipe.id, exec_id=execution.id)
                from hub.core.toolkit.tools.SendEmailTool import SendEmailTool

                email_tool = SendEmailTool()
                email_tool._run(
                    subject=f'Input Required for {recipe.name}',
                    body=link,
                    to_email=user.email
                )

                self.persist_interrupt_snapshot(execution, db_used)

                step_id = f"{step_number}.{loop_count}" if loop_count else step_number
                logger.info(
                    "Paused workflow step %s, loop iteration %s for human input",
                    step_number, loop_count,
                )
                return {
                    "step": step_id,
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
            metadata["username"] = user.username
            # Process input parameters
            input_vars = []
            input_params = step_data.get("input_params", [])
            for input_param in input_params:
                # Keep Prefect path behavior aligned with non-Prefect execute_step:
                # normalize accidental whitespace / NBSP in UI-provided fields.
                if "input" in input_param:
                    ip = normalize_spaces(input_param["input"])
                else:
                    input_param["input"] = None
                    ip = ""
                if not ip:
                    metadata[input_param["name"]] = ""
                elif ip == "#input" and input_item is not None:
                    # Handle #input reference for loops
                    if isinstance(input_item, (dict, list)):
                        ip = json.dumps(input_item)
                    else:
                        ip = str(input_item)
                    metadata[input_param["name"]] = ip
                    input_vars.append(
                        {"name": input_param["name"], "input": ip})
                elif "#" in ip:
                    # IMPORTANT: For Python code (contains escape sequences like \n), 
                    # handle escape sequences BEFORE replace_output substitution.
                    # Check for \n or \t which indicate code with formatting.
                    original_input = input_param.get("input", "")
                    if '\n' in original_input or '\t' in original_input or r'\n' in original_input or r'\t' in original_input:
                        # This is likely Python code - unescape to convert string representations
                        # of newlines/tabs to actual newline/tab characters
                        ip = original_input
                        # Replace non-breaking spaces (U+00A0) with regular spaces
                        ip = ip.replace('\xa0', ' ')
                        ip = ip.replace(r'\n', '\n').replace(r'\t', '\t').replace(r'\r', '\r')
                        ip = ip.replace(r'\"', '"').replace(r"\'", "'")
                    else:
                        # Non-code input: apply standard escape handling
                        ip = ip.replace(r'\n', '\n').replace(r'\t', '\t').replace(r'\r', '\r')
                        ip = ip.replace(r'\"', '"').replace(r"\'", "'")
                    
                    # Handle embedded #input references for loops (before other # substitutions)
                    if input_item is not None and "#input" in ip:
                        if isinstance(input_item, (dict, list)):
                            input_item_str = json.dumps(input_item)
                        else:
                            input_item_str = str(input_item)
                        ip = ip.replace("#input", input_item_str)
                    
                    field_type = input_param.get("field_type") or input_param.get("type", "text")
                    result = self.replace_output(
                        ip,
                        execution,
                        field_type,
                        db_used,
                        current_step=step_number
                    )
                    metadata[input_param["name"]] = result
                    input_vars.append(
                        {"name": input_param["name"], "input": result})
                else:
                    input_vars.append(
                        {"name": input_param["name"], "input": ip})
                    metadata[input_param["name"]] = ip

            # Process user input
            user_ip = step_data.get("user_input", "")
            if user_ip:
                # Handle #input reference for loops
                if input_item is not None and "#input" in user_ip:
                    if isinstance(input_item, (dict, list)):
                        input_item_str = json.dumps(input_item, indent=2)
                    else:
                        input_item_str = str(input_item)
                    user_ip = user_ip.replace("#input", input_item_str)
                elif "#" in user_ip:
                    user_ip = self.replace_output(user_ip, execution, "text", db_used, current_step=step_number)

            # CUSTOM AGENT
            custom_name = None
            # input_item is passed as parameter for loop context
            if "agent_type" in step_data:
                if step_data.get("agent_type") == "custom" or step_data.get("agent_type") == "custom-agent":
                    custom_name = "SkeletonGraphAgent"
                    metadata["agent_name"] = step_data.get("agent_name") or step_data.get("name") or "Unsaved agent"
                    metadata["system_prompt"] = step_data["system_prompt"]
                    metadata["input_variables"] = input_vars
                    metadata["use_mcp_tools"] = step_data.get("use_mcp_tools", False)
                    metadata["mcp_tools"] = step_data.get("mcp_tools", [])
                    metadata["skills"] = step_data.get("skills", [])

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
                elif step_data["agent_type"] == "custom-supervisor":
                    custom_name = "SupervisorGraphAgent"
                    # Get supervisor agent configuration from step_data
                    supervisor_config = step_data.get("supervisor_config", {}).copy()
                    workers_config = step_data.get("workers_config", [])
                    max_iterations = int(step_data.get("max_iterations", 10))
                    logging_config = step_data.get("logging_config", {})

                    # Handle input_params in supervisor_config (convert to input_variables format)
                    if "input_params" in supervisor_config and "input_variables" not in supervisor_config:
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
                                        ip = self.replace_output(ip, execution, field_type, db_used, current_step=step_number)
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
                                            ip = self.replace_output(ip, execution, field_type, db_used, current_step=step_number)
                                        processed_var["input"] = ip
                                processed_worker_vars.append(processed_var)
                            processed_worker["input_variables"] = processed_worker_vars
                        processed_workers_config.append(processed_worker)
                    workers_config = processed_workers_config

                    # Parse input_variables if present
                    input_variables = step_data.get("input_variables", [])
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
                                    ip = self.replace_output(ip, execution, field_type, db_used, current_step=step_number)
                                processed_var["input"] = ip
                        processed_input_vars.append(processed_var)
                    input_variables = processed_input_vars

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
                        "use_mcp_tools": step_data.get("use_mcp_tools", False)
                    }
                    metadata = supervisor_metadata
                elif step_data["agent_type"] == "custom-sequential":
                    custom_name = "SequentialGraphAgent"
                    # Get sequential agent configuration from step_data
                    nodes_config = step_data.get("nodes_config", [])
                    logging_config = step_data.get("logging_config", {})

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
                                            ip = self.replace_output(ip, execution, field_type, db_used, current_step=step_number)
                                        processed_var["input"] = ip
                                processed_node_vars.append(processed_var)
                            processed_node["input_variables"] = processed_node_vars
                        processed_nodes_config.append(processed_node)
                    nodes_config = processed_nodes_config

                    # Parse input_variables if present
                    input_variables = step_data.get("input_variables", [])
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
                                    ip = self.replace_output(ip, execution, field_type, db_used, current_step=step_number)
                                processed_var["input"] = ip
                        processed_input_vars.append(processed_var)
                    input_variables = processed_input_vars

                    # Build metadata for SequentialGraphAgent
                    sequential_metadata = {
                        "mode": "single",
                        "nodes": nodes_config,
                        "logging_config": logging_config,
                        "user_id": user_id,
                        "chat_history": metadata.get("chat_history", []),
                        "input_variables": input_variables,
                        "use_mcp_tools": step_data.get("use_mcp_tools", False)
                    }
                    metadata = sequential_metadata

            if custom_name:
                new_agent_name = custom_name
            else:
                new_agent_name = agent_name
            metadata["name"] = new_agent_name
            # Create and execute input payload
            from hub.main import _run_agent, main
            from hub.schemas.agents_schemas import BaseInput

            input_payload = BaseInput(
                sender="1f23a2b7-97e3-4cfe-b6e0-1f0af3ca2d51",
                type=step_data["type"],
                name=new_agent_name,
                user_input=user_ip,
                metadata=metadata
            )

            logger.info(
                "Invoking '%s' for workflow step %s, loop iteration %s",
                agent_name, step_number, loop_count,
            )
            if step_data["type"] == "agents":
                # Prefect tasks are already synchronous worker functions, so
                # run the async agent on this thread instead of routing through
                # hub.main's Django/ASGI thread bridge. This preserves the
                # active task context for SkeletonGraphAgent logs and prints.
                agent_module = importlib.import_module(
                    f"hub.core.agents.{new_agent_name}"
                )
                agent_class = getattr(agent_module, new_agent_name)
                result = asyncio.run(
                    _run_agent(agent_class, metadata, user_ip)
                )
            else:
                result = main(input_payload)
            logger.info(
                "Execution of '%s' finished for workflow step %s, loop iteration %s, success=%s",
                agent_name, step_number, loop_count, result.get("success", False),
            )

            if result["success"]:
                if step_data["type"] == "agents":
                    # Initialize variables to None to avoid UnboundLocalError
                    agent = None
                    agent_custom = None
                    agent_custom_supervisor = None
                    agent_custom_sequential = None
                    
                    # Get database ID from step_data if available (workflow nodes store the agent's DB id)
                    agent_db_id = step_data.get("id")
                    
                    agent_creator_id = step_data.get("created_by")

                    try:
                        if step_data.get("agent_type") == "custom" or step_data.get("agent_type") == "custom-agent":
                            if agent_db_id:
                                agent_custom = CustomAgent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                try:
                                    agent_custom = CustomAgent.objects.using(db_used).get(name=agent_name)
                                except CustomAgent.MultipleObjectsReturned:
                                    qs = CustomAgent.objects.using(db_used).filter(name=agent_name)
                                    agent_custom = (
                                        qs.filter(created_by_id=user_id).first()
                                        or (qs.filter(created_by_id=agent_creator_id).first() if agent_creator_id else None)
                                        or qs.first()
                                    )
                        elif step_data.get("agent_type") == "custom-supervisor":
                            if agent_db_id:
                                agent_custom_supervisor = CustomSupervisorAgent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                try:
                                    agent_custom_supervisor = CustomSupervisorAgent.objects.using(db_used).get(name=agent_name)
                                except CustomSupervisorAgent.MultipleObjectsReturned:
                                    qs = CustomSupervisorAgent.objects.using(db_used).filter(name=agent_name)
                                    agent_custom_supervisor = (
                                        qs.filter(created_by_id=user_id).first()
                                        or (qs.filter(created_by_id=agent_creator_id).first() if agent_creator_id else None)
                                        or qs.first()
                                    )
                        elif step_data.get("agent_type") == "custom-sequential":
                            if agent_db_id:
                                agent_custom_sequential = CustomSequentialAgent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                try:
                                    agent_custom_sequential = CustomSequentialAgent.objects.using(db_used).get(name=agent_name)
                                except CustomSequentialAgent.MultipleObjectsReturned:
                                    qs = CustomSequentialAgent.objects.using(db_used).filter(name=agent_name)
                                    agent_custom_sequential = (
                                        qs.filter(created_by_id=user_id).first()
                                        or (qs.filter(created_by_id=agent_creator_id).first() if agent_creator_id else None)
                                        or qs.first()
                                    )
                        else:
                            if agent_db_id:
                                agent = Agent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                agent = Agent.objects.using(db_used).get(name=agent_name)
                    except (CustomAgent.DoesNotExist, CustomSupervisorAgent.DoesNotExist, 
                            CustomSequentialAgent.DoesNotExist, Agent.DoesNotExist) as e:
                        logger.warning(f"Agent '{agent_name}' (id={agent_db_id}) not found in database, tracking token usage without agent reference: {e}")
                    
                    token_usage_data = {
                        "user": user,
                        "cost": result["metainfo"].get("total_cost", 0),
                        "token_count": result["metainfo"].get("total_tokens", 0),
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
                    # This ensures token/cost tracking works for workflow-defined agents
                    if recipe:
                        token_usage_data["recipe"] = recipe
                    if execution:
                        token_usage_data["execution"] = execution
                    TokenUsage.objects.using(db_used).create(**token_usage_data)

                # Update execution history with stepwise operation
                # Use step_number (from graph) rather than step_data["step"] to
                # guard against data-aliasing between nodes that share the same
                # tool definition.
                canonical_step = step_number
                with transaction.atomic(using=db_used):
                    history = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution.id)
                    stepwise_op = history.stepwise_op or {}
                    step_output = result.get("file_path") or result["message"]
                    stepwise_op[str(canonical_step)] = step_output
                    history.stepwise_op = stepwise_op
                    history.save(using=db_used)

                step_id = f"{canonical_step}.{loop_count}" if loop_count else canonical_step
                logger.info(
                    "Completed workflow step %s, loop iteration %s, tokens=%s",
                    canonical_step,
                    loop_count,
                    result.get("metainfo", {}).get("total_tokens", 0),
                )
                return {
                    "step": step_id,
                    "status": "success",
                    "metainfo": result["metainfo"],
                    "output": result["message"]
                }
            else:
                if step_data["type"] == "agents":
                    # Initialize variables to None to avoid UnboundLocalError
                    agent = None
                    agent_custom = None
                    agent_custom_supervisor = None
                    agent_custom_sequential = None
                    
                    # Get database ID from step_data if available (workflow nodes store the agent's DB id)
                    agent_db_id = step_data.get("id")
                    agent_creator_id = step_data.get("created_by")

                    try:
                        if step_data.get("agent_type") == "custom" or step_data.get("agent_type") == "custom-agent":
                            if agent_db_id:
                                agent_custom = CustomAgent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                try:
                                    agent_custom = CustomAgent.objects.using(db_used).get(name=agent_name)
                                except CustomAgent.MultipleObjectsReturned:
                                    qs = CustomAgent.objects.using(db_used).filter(name=agent_name)
                                    agent_custom = (
                                        qs.filter(created_by_id=user_id).first()
                                        or (qs.filter(created_by_id=agent_creator_id).first() if agent_creator_id else None)
                                        or qs.first()
                                    )
                        elif step_data.get("agent_type") == "custom-supervisor":
                            if agent_db_id:
                                agent_custom_supervisor = CustomSupervisorAgent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                try:
                                    agent_custom_supervisor = CustomSupervisorAgent.objects.using(db_used).get(name=agent_name)
                                except CustomSupervisorAgent.MultipleObjectsReturned:
                                    qs = CustomSupervisorAgent.objects.using(db_used).filter(name=agent_name)
                                    agent_custom_supervisor = (
                                        qs.filter(created_by_id=user_id).first()
                                        or (qs.filter(created_by_id=agent_creator_id).first() if agent_creator_id else None)
                                        or qs.first()
                                    )
                        elif step_data.get("agent_type") == "custom-sequential":
                            if agent_db_id:
                                agent_custom_sequential = CustomSequentialAgent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                try:
                                    agent_custom_sequential = CustomSequentialAgent.objects.using(db_used).get(name=agent_name)
                                except CustomSequentialAgent.MultipleObjectsReturned:
                                    qs = CustomSequentialAgent.objects.using(db_used).filter(name=agent_name)
                                    agent_custom_sequential = (
                                        qs.filter(created_by_id=user_id).first()
                                        or (qs.filter(created_by_id=agent_creator_id).first() if agent_creator_id else None)
                                        or qs.first()
                                    )
                        else:
                            if agent_db_id:
                                agent = Agent.objects.using(db_used).get(id=agent_db_id)
                            else:
                                agent = Agent.objects.using(db_used).get(name=agent_name)
                    except (CustomAgent.DoesNotExist, CustomSupervisorAgent.DoesNotExist, 
                            CustomSequentialAgent.DoesNotExist, Agent.DoesNotExist) as e:
                        logger.warning(f"Agent '{agent_name}' (id={agent_db_id}) not found in database, tracking token usage without agent reference: {e}")
                    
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
                    TokenUsage.objects.using(db_used).create(**token_usage_data)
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
                "step": step_number,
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

            # Only write Failed status to DB on the final attempt to avoid overwriting
            # a later successful retry with a premature Failed status
            if attempt > 3:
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

            step_id = f"{step_number}.{loop_count}" if loop_count else step_number
            error_result = {
                "step": step_id,
                "status": "failed",
                "metainfo": str(e),
                "output": None
            }

            raise e

    @flow(log_prints=True)
    def execute_workflow(self, data: Dict[str, List], db_used: str,
                         recipe_id: Optional[int] = None, user_id: Optional[int] = None,
                         execution_id: Optional[int] = None, start_step=None, Priority=1,
                         session_id: Optional[str] = None) -> Dict[str, Any]:
        """Execute workflow with dependency-aware parallel processing"""
        from prefect import get_run_logger
        from recipes.models import Recipe  # Import here to avoid circular imports

        logger = get_run_logger()
        logger.info(
            "Starting workflow execution with work queue: %s", WORK_POOL_NAME)

        def normalize_step(step_value):
            if isinstance(step_value, int):
                return step_value
            if isinstance(step_value, float):
                return int(step_value)
            if isinstance(step_value, str):
                try:
                    return int(step_value.split(".", 1)[0])
                except ValueError:
                    return None
            return None

        stepwise_status = []
        tokens_consumed = 0
        status = 'Completed'

        try:
            # generate or retain session_id for tracing (matches standalone wrapper behavior)
            if session_id is None:
                session_id = str(uuid.uuid4())

            user = User.objects.using(db_used).get(id=user_id) if user_id else None
            recipe = Recipe.objects.using(db_used).get(id=recipe_id) if recipe_id else None
            execution = ExecutionHistory.objects.using(db_used).get(
                id=execution_id) if execution_id else None
            # Resume / worker paths may pass execution_id only; interrupt email needs recipe.id
            if execution is not None and recipe is None:
                recipe = execution.recipe

            # Initialize execution if needed
            if recipe and not execution:
                execution = self.handle_execution_history(
                    process="create", recipe=recipe, data=data, db_used=db_used
                )
                stepwise_status = []
            elif execution:
                # mark in progress and ensure we refresh from DB to get latest op
                execution.status = "In Progress"
                execution.save(using=db_used)
                existing_statuses = execution.stepwise_status or []
                stepwise_status = [dict(entry) for entry in existing_statuses]

                if not execution.stepwise_op:
                    try:
                        interrupt = ExecutionInterrupt.objects.using(db_used).get(exec_history=execution)
                        if interrupt.output:
                            execution.stepwise_op = interrupt.output
                            execution.save(using=db_used, update_fields=["stepwise_op"])
                    except ExecutionInterrupt.DoesNotExist:
                        pass
            else:
                stepwise_status = []

            # Get user access
            user_access = UserAccess.objects.using(db_used).get(user=user)

            # ---------PROCESS START STEP-----------------
            if start_step:
                existing_success_steps = {
                    normalize_step(entry.get("step"))
                    for entry in stepwise_status
                    if entry.get("status") == "success"
                    and normalize_step(entry.get("step")) is not None
                }

                nodes_to_keep = []
                for step_node in data["nodes"]:
                    step = step_node["data"]
                    normalized_step = normalize_step(step["step"])
                    if normalized_step is not None and normalized_step < start_step:
                        if normalized_step not in existing_success_steps:
                            stepwise_status.append(
                                {"step": step["step"],
                                 "status": "success", "metainfo": {}}
                            )
                            existing_success_steps.add(normalized_step)
                    else:
                        nodes_to_keep.append(step_node)
                data["nodes"] = nodes_to_keep

            # Build dependency graph
            graph = self.build_dependency_graph(data)

            # For resume runs, mark previously completed steps so dependencies resolve
            if start_step:
                previously_completed = {
                    normalize_step(entry.get("step"))
                    for entry in stepwise_status
                    if entry.get("status") == "success"
                    and normalize_step(entry.get("step")) is not None
                    and normalize_step(entry.get("step")) < start_step
                }
                graph.completed_steps.update(previously_completed)

            logger.info("GRAPH IS READY")
            
            # Debug: Log all step data
            logger.info("=" * 80)
            logger.info("DEBUG: Printing all steps in the graph:")
            logger.info("=" * 80)
            for step_num, step_obj in graph.steps.items():
                logger.info(f"\nStep {step_num}: dependencies={step_obj.dependencies}")
                logger.info(f"  Data: {json.dumps(step_obj.data, indent=2, default=str)}")
                logger.info(f"  Agent name: {step_obj.data.get('name', 'N/A')}")
                logger.info(f"  Agent type: {step_obj.data.get('type', 'N/A')}")
                logger.info(f"  Agent type field: {step_obj.data.get('agent_type', 'N/A')}")
                if step_obj.data.get('type') == 'agents':
                    logger.info(f"  Is custom agent check needed: YES")
            logger.info("=" * 80)

            # Process steps respecting dependencies
            # Continue loop if graph steps are not all completed OR if there are pending loop steps
            while not graph.all_completed() or self.has_pending_loop_steps(data, graph):
                # Get steps that are ready to execute
                ready_steps = graph.get_ready_steps()

                if not ready_steps:
                    # Check if there are loop steps that need to be processed
                    # Loop steps are not in the dependency graph, so we need to check manually
                    loop_steps_to_process = []
                    
                    # Build node id -> step number for edge-based deps
                    id_to_step: Dict[str, int] = {}
                    for n in data["nodes"]:
                        nid, d = n.get("id"), n.get("data") or {}
                        step = d.get("step") if isinstance(d, dict) else None
                        if nid is not None and step is not None:
                            id_to_step[str(nid)] = step
                    
                    for node in data["nodes"]:
                        step_data = node["data"]
                        if step_data.get("type") == "for-loop-start":
                            loop_step_num = step_data["step"]
                            # Check if this loop step hasn't been completed yet
                            if loop_step_num not in graph.completed_steps:
                                # Check if dependencies are satisfied
                                loop_deps = set()
                                # Check input_params for dependencies
                                for input_param in step_data.get("input_params", []):
                                    ip = input_param.get("input", "")
                                    if "#" in str(ip):
                                        loop_deps.update(self.extract_dependencies(str(ip)))
                                
                                # Check edge-based dependencies
                                for e in data.get("edges") or []:
                                    sid, tid = e.get("source"), e.get("target")
                                    if sid is not None and tid is not None:
                                        ts = id_to_step.get(str(tid))
                                        if ts == loop_step_num:
                                            ss = id_to_step.get(str(sid))
                                            if ss is not None:
                                                loop_deps.add(ss)
                                
                                # Check if all dependencies are completed
                                if loop_deps.issubset(graph.completed_steps):
                                    loop_steps_to_process.append((loop_step_num, step_data))
                    
                    if loop_steps_to_process:
                        # Process loop steps sequentially (they can't run in parallel)
                        loop_interrupted = False
                        for loop_step_num, loop_step_data in loop_steps_to_process:
                            steps_to_loop = loop_step_data.get("loopingSteps", [])
                            
                            logger.info(f"Processing loop step {loop_step_num} with {len(steps_to_loop)} steps to loop")
                            
                            # Process the loop
                            loop_status, loop_tokens = self.process_loop(
                                data_nodes=data["nodes"],
                                step_data=loop_step_data,
                                steps_to_loop=steps_to_loop,
                                loop_step_number=loop_step_num,
                                start_step=start_step,
                                stepwise_status=stepwise_status,
                                user_id=user.id if user else None,
                                recipe_id=recipe.id if recipe else None,
                                execution_id=execution.id if execution else None,
                                db_used=db_used
                            )
                            
                            tokens_consumed += loop_tokens
                            
                            # Handle interruption
                            if loop_status == "Interrupted":
                                status = "Interrupted"
                                loop_interrupted = True
                                if execution:
                                    self.persist_interrupt_snapshot(execution, db_used)
                                break
                            
                            # Mark loop step as completed
                            graph.mark_completed(loop_step_num)
                            
                            # Mark all looping steps as completed
                            # This is necessary for steps after the loop that depend on loop body steps
                            # (e.g., step 18 depends on #17 where 17 is inside the loop)
                            for looping_step in steps_to_loop:
                                graph.mark_completed(looping_step)
                            
                            # Mark the corresponding loop end step as completed
                            end_node_id = loop_step_data.get("endNodeId")
                            if end_node_id:
                                for node in data["nodes"]:
                                    nd = node.get("data", {})
                                    if node.get("id") == str(end_node_id) and nd.get("type") == "for-loop-end":
                                        graph.mark_completed(nd["step"])
                                        break
                            
                            # Note: Status entries for for-loop-start and for-loop-end are added inside process_loop
                        
                        if loop_interrupted:
                            break
                        continue
                    
                    # If no loop steps and no ready steps, check for circular dependency
                    if not loop_steps_to_process:
                        raise Exception("Circular dependency detected or no ready steps")

                # Submit tasks to worker queue for parallel execution
                futures = []
                step_to_future_map = {}

                logger.info(
                    f"Submitting {len(ready_steps)} tasks for parallel execution by workers")

                for step in ready_steps:
                    step_num = step.step_number
                    task_name = step.data["name"]
                    
                    # Debug: Log step data being processed
                    logger.info(f"\nDEBUG: Processing step {step_num} - {task_name}")
                    logger.info(f"  Full step.data: {json.dumps(step.data, indent=2, default=str)}")
                    logger.info(f"  agent_type: {step.data.get('agent_type', 'NOT SET')}")
                    logger.info(f"  type: {step.data.get('type', 'NOT SET')}")
                    logger.info(f"  name: {step.data.get('name', 'NOT SET')}")

                    # Create a unique task name for this run
                    unique_task_id = f"{task_name}_{step_num}_{datetime.now().timestamp()}"

                    def named_process_step(*args, **kwargs):
                        task_logger = get_run_logger()
                        task_logger.info(f"Executing task: {task_name}")
                        return self.process_step(*args, **kwargs)

                    named_process_step.__name__ = f"{recipe.name}_{task_name}_{datetime.now().timestamp()}" if recipe else f"process_{task_name}_{datetime.now().timestamp()}"
                    dynamic_task = task(
                        task_run_name=unique_task_id,
                        log_prints=True,
                        retries=3,
                        retry_delay_seconds=[30, 60, 120],
                    )(named_process_step)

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
                interrupt_triggered = False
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
                            if execution:
                                self.persist_interrupt_snapshot(execution, db_used)
                            interrupt_triggered = True
                        else:
                            stepwise_status.append({
                                "step": step_num,
                                "status": result["status"],
                                "metainfo": result["metainfo"]
                            })
                            
                            logger.info(f"Appended status for step {step_num}: {result['status']}. Total steps in stepwise_status: {len(stepwise_status)}")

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

                    if result["status"] != "interrupted":
                        # Only mark completed steps so dependent nodes wait until resume
                        graph.mark_completed(step_num)
                        
                        # Save stepwise_status immediately after each step completes for UI updates
                        # This ensures the UI sees step status updates in real-time, especially for the last step
                        if execution and not interrupt_triggered:
                            with transaction.atomic(using=db_used):
                                locked_execution = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution.id)
                                # Always use the in-memory stepwise_status which includes the just-completed step
                                locked_execution.stepwise_status = stepwise_status
                                locked_execution.save(using=db_used)
                                logger.info(f"Saved stepwise_status after step {step_num} completion. Total entries: {len(stepwise_status)}")

                    if interrupt_triggered:
                        break

                # Save stepwise_status to database after each batch of steps completes
                # (This is a fallback in case the per-step save above didn't execute)
                if execution and not interrupt_triggered:
                    with transaction.atomic(using=db_used):
                        locked_execution = ExecutionHistory.objects.using(db_used).select_for_update().get(id=execution.id)
                        locked_execution.stepwise_status = stepwise_status
                        locked_execution.save(using=db_used)

                if interrupt_triggered:
                    break

            # Update recipe if needed
            if recipe:
                recipe.save(using=db_used)

            # Update execution history
            if execution:
                # Log stepwise_status before final save to debug step 5 issue
                logger.info(f"Final save: stepwise_status has {len(stepwise_status)} entries")
                if stepwise_status:
                    logger.info(f"Steps in stepwise_status: {[s.get('step') for s in stepwise_status]}")
                    logger.info(f"Last step in stepwise_status: {stepwise_status[-1]}")
                
                # Ensure execution is refreshed from DB to include stepwise_op updates from workers
                # But we'll use our in-memory stepwise_status which is guaranteed to be up-to-date
                try:
                    execution.refresh_from_db()
                    # Verify stepwise_status in DB before overwriting
                    db_stepwise_status = execution.stepwise_status or []
                    logger.info(f"DB stepwise_status before final save: {[s.get('step') for s in db_stepwise_status] if db_stepwise_status else 'empty'}")
                except Exception:
                    execution = ExecutionHistory.objects.using(db_used).get(id=execution.id)

                self.handle_execution_history(
                    process="record",
                    execution_id=execution.id,      # int → hits the select_for_update branch at line 1248
                    status=status,
                    stepwise_status=stepwise_status,
                    # remove op entirely → per line 1264, handler keeps the freshest DB value under the lock
                    db_used=db_used,
                )
                
                # Verify the save was successful by reading back from DB
                execution.refresh_from_db()
                final_stepwise_status = execution.stepwise_status or []
                logger.info(f"DB stepwise_status after final save: {[s.get('step') for s in final_stepwise_status] if final_stepwise_status else 'empty'}")
                if final_stepwise_status:
                    logger.info(f"Last step in DB after final save: {final_stepwise_status[-1]}")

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
                     start_step=None, Priority=1, session_id: Optional[str] = None) -> Dict[str, Any]:
    """
    Standalone version of execute_workflow that Prefect can find via entrypoint.
    This wrapper delegates to the class method.
    """
    logger = get_run_logger()

    # Generate session_id if not provided
    if session_id is None:
        session_id = str(uuid.uuid4())

    logger.info(
        f"Starting standalone execute_workflow with recipe_id={recipe_id}, user_id={user_id}, session_id={session_id}")

    # Create an instance of the engine
    engine = ParallelWorkflowEngine()

    # Call the class method
    def named_process_step(*args, **kwargs):
        return  engine.execute_workflow(*args, **kwargs)

    recipe = None
    if recipe_id:
        recipe = Recipe.objects.using(db_used).get(id=recipe_id)
    elif execution_id:
        execution = ExecutionHistory.objects.using(db_used).get(id=execution_id)
        recipe = execution.recipe if execution else None

    effective_recipe_id = recipe_id if recipe_id else (recipe.id if recipe else None)

    recipe_name = recipe.name if recipe else "Recipe"
    unique_recipe_id = f"{recipe_name}_{datetime.now()}"
    named_process_step.__name__ = f'{recipe_name}_{datetime.now().strftime("%d-%m-%Y %H:%M %p")}'
    dynamic_task = flow(flow_run_name=unique_recipe_id,log_prints=True)(named_process_step)

    # Call the class method
    return dynamic_task(
        data=data,
        recipe_id=effective_recipe_id,
        user_id=user_id,
        execution_id=execution_id,
        start_step=start_step,
        Priority=Priority,
        db_used=db_used,
        session_id=session_id
    )


@flow(log_prints=True)
def Engine(data: Dict[str, List], db_used: str,
           recipe=None, user=None,
           execution=None, start_step=None, schedule=False, trigger=None, session_id=None):
    """
    Main entry point for workflow execution.
    This flow will be executed directly instead of using deployments.
    """
    from prefect.deployments import run_deployment

    logger = get_run_logger()
    
    # Generate session_id if not provided
    if session_id is None:
        session_id = str(uuid.uuid4())
    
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

    # For scheduled deployments, use recipe.name to allow easy lookup
    # For manual executions, use a unique name to avoid overwriting scheduled deployments
    if schedule and trigger:
        deployment_name = recipe.name if hasattr(recipe, 'name') else 'flow'
        unique_id = deployment_name
        recipe_name = deployment_name
    else:
        # Use unique name for manual executions to prevent overwriting scheduled deployments
        recipe_name = recipe.name if hasattr(recipe, 'name') else 'flow'
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        execution_suffix = f"-exec-{execution_id}" if execution_id is not None else ""
        unique_id = f"{recipe_name}-manual-{timestamp}{execution_suffix}"
    
    username = user.username if user and hasattr(user, 'username') else "Unknown"
    user_full_name = f"{user.first_name} {user.last_name}".strip() if user else "Unknown"
    if not user_full_name:
        user_full_name = username
    
    logger.info(f"Starting Engine flow with ID: {unique_id}")
    logger.info(f"Schedule mode: {schedule}, Deployment name: {unique_id}")
    logger.info(f"Tasks will be distributed to workers via queue: {WORK_POOL_NAME}")

    engine = ParallelWorkflowEngine()
    tag = os.getenv("FRONTEND_HOST", WORK_POOL_NAME)

    from langfuse import propagate_attributes
    from langfuse_client import langfuse

    with langfuse.start_as_current_observation(
        as_type="span",
        name=f"PrefectEngine: {recipe_name}"
    ) as span:
        with propagate_attributes(
            session_id=session_id,
            user_id=str(user_id) if user_id else None,
            metadata={
                "recipe_name": recipe_name,
                "recipe_id": recipe_id,
                "execution_id": execution_id,
                "username": username,
                "user_full_name": user_full_name,
                "execution_type": "scheduled" if schedule else "manual",
                "workflow_nodes_count": len(data.get("nodes", [])) if isinstance(data, dict) else 0,
                "start_step": start_step,
                "deployment_id": None,  # Will be updated after creation
                "schedule_trigger": trigger if schedule else None
            }
        ):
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
                    "session_id": session_id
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
                    logger.info(f"Creating scheduled deployment: {unique_id} with schedule: {trigger}")
                    deployment_id = deployment.deploy(
                        name=unique_id,
                        work_pool_name=WORK_POOL_NAME,
                        parameters=serializable_params,
                        tags=["scheduled"],
                        build=False,
                        ignore_warnings=True,
                        schedule=rr_schedule,
                    )
                    logger.info(f"Scheduled deployment created successfully: {deployment_id}")
                else:
                    logger.info(f"Creating manual execution deployment: {unique_id} (will not overwrite scheduled deployments)")
                    deployment_id = deployment.deploy(
                        name=unique_id,
                        work_pool_name=WORK_POOL_NAME,
                        parameters=serializable_params,
                        tags=[f'{tag}', f'{datetime.now().strftime("%d-%m-%Y")}', 'manual-execution'],
                        build=False,
                        ignore_warnings=True,
                    )
                    logger.info(f"Manual execution deployment created successfully: {deployment_id}")

                # ===== 4. UPDATE DEPLOYMENT PATH =====

                # Run the async function to update the storage path
                success = asyncio.run(update_deployment_path(
                    deployment_id, SERVER_WORK_DIR))

                # ===== 5. RUN DEPLOYMENT =====
                # Primary method - Run after successful path update
                flow_run_id = None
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
                        flow_run_id = str(flow_run.id) if hasattr(flow_run, 'id') else None
                        logger.info(f"Started flow run with ID: {flow_run_id}")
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
                                    flow_run_id = str(flow_run.id) if hasattr(flow_run, 'id') else None
                                    logger.info(f"Started flow run with ID: {flow_run_id}")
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

                # Update span with execution details
                span.update(
                    input={
                        "recipe_name": recipe_name,
                        "recipe_id": recipe_id,
                        "execution_type": "scheduled" if schedule else "manual",
                        "workflow_nodes_count": len(data.get("nodes", [])) if isinstance(data, dict) else 0,
                        "start_step": start_step
                    },
                    output={
                        "success": True,
                        "deployment_id": str(deployment_id),
                        "flow_run_id": flow_run_id,
                        "execution_initiated": True
                    }
                )
                langfuse.flush()

                return {"success": True}

            except Exception as e:
                traceback_ = traceback.format_exc()
                logger.error(f"Flow {unique_id} failed: {str(e)}")
                
                span.update(
                    input={
                        "recipe_name": recipe_name,
                        "recipe_id": recipe_id,
                        "execution_type": "scheduled" if schedule else "manual"
                    },
                    output={
                        "success": False,
                        "error": str(e),
                        "error_type": type(e).__name__
                    },
                    level="ERROR"
                )
                langfuse.flush()
                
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