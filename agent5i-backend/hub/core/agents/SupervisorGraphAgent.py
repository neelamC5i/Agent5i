"""
Module Name: SupervisorGraphAgent
Description: This module contains a multi-agent supervisor system built with LangGraph that provides
             a flexible framework for creating multi-agent systems where a supervisor agent routes
             tasks to specialized worker agents. All configuration is dynamically loaded from user input.
Author: Abhishek Singh
Last Modified: 2025-12-24
"""

import copy
from colorama import Fore, Style
import asyncio, logging, re, ast, json, os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict, Annotated, Sequence, Union

from hub.config import LLM_METHOD, LLM_CONFIG
from hub.core.llm.base import get_llm_instance
from hub.core.agents.SkeletonGraphAgent import SkeletonGraphAgent

from langchain_core.tools import BaseTool
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, END
from langchain_community.callbacks import get_openai_callback
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage, BaseMessage
from pydantic import Field, create_model

# Configure logging
logger = logging.getLogger(__name__)

class SupervisorState(TypedDict):
    """
    Represents the state of the supervisor multi-agent system.
    """
    messages: Annotated[Sequence[BaseMessage], add_messages]  # List of messages exchanged
    input_variables: Dict[str, Any]  # Input variables provided to the system
    next_agent: Optional[str]  # The next agent to route to (set by supervisor)
    # Can be a structured dict (when outputType is configured) OR a plain string (direct response mode)
    final_response: Optional[Any]  # Final response payload
    agent_responses: Dict[str, Any]  # Store responses from each agent
    iteration_count: int  # Track number of iterations to prevent infinite loops

class SupervisorGraphAgent:
    """
    A flexible multi-agent supervisor system built with LangGraph that takes all configuration from user input.
    
    The supervisor agent can:
    - Use tools to gather information before routing decisions
    - Respond with structured output when appropriate
    - Route tasks to specialized worker agents
    
    The supervisor can be configured with:
    - System prompt
    - Rules
    - Tools (optional)
    - Structured output format (optional)
    - Input variables (optional)
    - LLM configuration
    
    Each worker agent can be configured independently with:
    - System prompt
    - Rules
    - Input variables
    - LLM configuration
    - Output structure
    - Tools
    
    Args:
        metadata (Dict[str, Any]): Configuration dictionary containing:
            - supervisor (Dict): Supervisor agent configuration:
                - system_prompt (str): Base system prompt for supervisor
                - rules (List[Dict]): Rules to be applied
                - model (Dict): LLM model configuration
                - temperature (float): Temperature for LLM
                - tokens (int): Max tokens for LLM response
                - tools (List[str]): List of tool names for supervisor (optional)
                - outputType (List[Dict]): Output structure for supervisor (optional)
                - input_variables (List[Dict]): Input variables for supervisor (optional)
            - workers (List[Dict]): List of worker agent configurations, each with:
                - name (str): Unique name/identifier for the worker agent
                - system_prompt (str): System prompt for the worker
                - rules (List[Dict]): Rules for the worker
                - model (Dict): LLM model configuration
                - temperature (float): Temperature for LLM
                - tokens (int): Max tokens
                - tools (List[str]): List of tool names
                - use_mcp_tools (bool): Whether to enable MCP tools for this worker (optional)
                - mcp_tools (List[str]): Optional list of MCP tool names to include for this worker.
                  If specified, only these MCP tools will be loaded. If not specified,
                  all available MCP tools will be loaded when use_mcp_tools is True.
                - outputType (List[Dict]): Output structure (optional)
                - input_variables (List[Dict]): Input variables (optional)
            - max_iterations (int): Maximum number of supervisor routing iterations (default: 10)
            - user_id: User ID for LLM configuration
            - logging_config (Dict): Logging configuration:
                - enable_file_logging (bool): Enable saving logs to file (default: False)
                - log_file_path (str): Path to log file (default: logs/supervisor_agent_YYYYMMDD_HHMMSS.log)
                - log_level (str): Logging level (default: INFO)
    """

    def __init__(self, metadata: Dict[str, Any]):
        """
        Initializes the SupervisorGraphAgent with the provided metadata.
        
        Note: For MCP tools support, use the async factory method `create()` instead.

        Args:
            metadata (Dict[str, Any]): Configuration dictionary for the supervisor system.
        """
        # Extract supervisor configuration
        self.supervisor_config = metadata.get("supervisor", {})
        self.workers_config = metadata.get("workers", [])
        self.max_iterations = metadata.get("max_iterations", 10)
        self.user_id = metadata.get("user_id", "")
        self.use_mcp_tools = metadata.get("use_mcp_tools", False)
        
        if not self.workers_config:
            raise ValueError("At least one worker agent must be configured in 'workers'")
        
        # Configure logging
        self._configure_logging(metadata.get("logging_config", {}))
        
        # Parse supervisor input variables
        self._parse_supervisor_input_variables()
        
        # Parse structured output for supervisor
        self._parse_supervisor_structured_output()
        
        # Create Pydantic model for structured output
        self._create_supervisor_pydantic_model()
        
        # Configure supervisor tools
        self._configure_supervisor_tools()
        
        # Initialize worker agents container
        self.worker_agents = {}
        # Store worker configs for later access to input_variables
        self.worker_configs = {worker.get("name"): worker for worker in self.workers_config if worker.get("name")}
        
        # If not using MCP tools, create agents synchronously
        if not self.use_mcp_tools:
            self._create_worker_agents_sync()
            
            # Configure supervisor LLM
            self._configure_supervisor_llm()
            
            # Build the supervisor graph
            self._build_supervisor_graph()
            
            self._log_info(f"SupervisorGraphAgent initialized with {len(self.worker_agents)} worker agents")
            if self.supervisor_tools:
                self._log_info(f"Supervisor configured with {len(self.supervisor_tools)} tools")
            if self.supervisor_pydantic_model:
                self._log_info("Supervisor configured with structured output")
            if self.supervisor_input_variables:
                self._log_info(f"Supervisor configured with {len(self.supervisor_input_variables)} input variables")

    @classmethod
    async def create(cls, metadata: Dict[str, Any]):
        """
        Async factory method to create and configure a SupervisorGraphAgent instance.
        This is required when MCP tools are used by any worker agent.

        Args:
            metadata (Dict[str, Any]): Configuration dictionary.

        Returns:
            SupervisorGraphAgent: Configured instance.
        """
        # Force use_mcp_tools to True when using create()
        metadata["use_mcp_tools"] = True
        
        self = cls(metadata)
        
        # Create worker agents asynchronously
        await self._create_worker_agents_async()
        
        # Configure supervisor LLM
        self._configure_supervisor_llm()
        
        # Build the supervisor graph
        self._build_supervisor_graph()
        
        self._log_info(f"SupervisorGraphAgent initialized with {len(self.worker_agents)} worker agents (async)")
        if self.supervisor_tools:
            self._log_info(f"Supervisor configured with {len(self.supervisor_tools)} tools")
        if self.supervisor_pydantic_model:
            self._log_info("Supervisor configured with structured output")
        if self.supervisor_input_variables:
            self._log_info(f"Supervisor configured with {len(self.supervisor_input_variables)} input variables")
        
        return self

    def _configure_logging(self, logging_config: Dict[str, Any]):
        """
        Configures logging with optional file logging.
        
        Args:
            logging_config (Dict[str, Any]): Logging configuration dictionary
        """
        self.enable_file_logging = logging_config.get("enable_file_logging", False)
        self.log_file_path = logging_config.get("log_file_path")
        self.log_level = getattr(logging, logging_config.get("log_level", "INFO").upper(), logging.INFO)
        
        # Create file handler if enabled
        if self.enable_file_logging:
            if not self.log_file_path:
                # Generate default log file path
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                log_dir = Path("logs")
                log_dir.mkdir(exist_ok=True)
                self.log_file_path = log_dir / f"supervisor_agent_{timestamp}.log"
            else:
                # Ensure unique log file name by appending timestamp if path is provided
                log_path = Path(self.log_file_path)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # Include milliseconds for uniqueness
                
                # Extract base name and extension
                base_name = log_path.stem
                extension = log_path.suffix or ".log"
                
                # Create unique filename: base_name_timestamp.extension
                unique_filename = f"{base_name}_{timestamp}{extension}"
                self.log_file_path = log_path.parent / unique_filename
            
            # Ensure log directory exists
            log_path = Path(self.log_file_path)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create file handler
            file_handler = logging.FileHandler(self.log_file_path)
            file_handler.setLevel(self.log_level)
            
            # Create formatter
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            
            # Add handler to logger
            logger.addHandler(file_handler)
            logger.setLevel(self.log_level)
            
            logger.info(f"File logging enabled. Logging to: {self.log_file_path}")
        else:
            self.log_file_path = None
            logger.info("File logging disabled. Using console logging only.")

    def _log_agent_processing(self, messages: List[BaseMessage], has_tools: bool = False, node_type: str = "SUPERVISOR"):
        """
        Log supervisor processing in the same format as worker agents.
        
        Args:
            messages: List of messages being processed
            has_tools: Whether the supervisor has tools configured
            node_type: Type of node (SUPERVISOR, WORKER, etc.)
        """
        separator = "=" * 80
        tools_label = " (with tools)" if has_tools else ""
        
        print(Style.BRIGHT + Fore.BLUE + f"\n{separator}")
        print(Fore.CYAN + f"{node_type} PROCESSING{tools_label}")
        print(Style.BRIGHT + Fore.BLUE + f"{separator}")
        
        # Extract and display system prompt (full, no truncation)
        system_messages = [msg for msg in messages if isinstance(msg, SystemMessage)]
        if system_messages:
            system_prompt = system_messages[0].content
            print(Fore.YELLOW + "\n[SYSTEM PROMPT]:")
            print(Fore.WHITE + system_prompt)
        
        # Extract and display user messages (full, no truncation)
        user_messages = [msg for msg in messages if isinstance(msg, HumanMessage)]
        if user_messages:
            print(Fore.YELLOW + f"\n[USER MESSAGES] ({len(user_messages)}):")
            for i, msg in enumerate(user_messages, 1):
                content = msg.content if isinstance(msg.content, str) else str(msg.content)
                print(Fore.WHITE + f"  {i}. {content}")
        
        # Display LLM configuration
        print(Fore.YELLOW + "\n[LLM CONFIGURATION]:")
        print(Fore.WHITE + f"  Model: {self.supervisor_model_name}")
        print(Fore.WHITE + f"  Temperature: {self.supervisor_temperature}")
        print(Fore.WHITE + f"  Max Tokens: {self.supervisor_max_tokens}")
        if self.supervisor_tools:
            tool_names = [tool.name if hasattr(tool, 'name') else str(tool.__class__.__name__) for tool in self.supervisor_tools]
            print(Fore.WHITE + f"  Tools: {', '.join(tool_names[:5])}" + (f" (+{len(tool_names)-5} more)" if len(tool_names) > 5 else ""))
        if self.supervisor_pydantic_model:
            output_fields = list(self.supervisor_output_fields.keys()) if hasattr(self, 'supervisor_output_fields') else []
            print(Fore.WHITE + f"  Structured Output: {', '.join(output_fields)}")
        
        print(Style.BRIGHT + Fore.BLUE + f"{separator}\n")
        
        # File logging (if enabled)
        if self.enable_file_logging:
            logger.info(f"\n{separator}")
            logger.info(f"{node_type} PROCESSING{tools_label}")
            logger.info(f"{separator}")
            if system_messages:
                logger.info(f"[SYSTEM PROMPT]:\n{system_messages[0].content}")
            if user_messages:
                logger.info(f"[USER MESSAGES] ({len(user_messages)}):")
                for i, msg in enumerate(user_messages, 1):
                    logger.info(f"  {i}. {msg.content}")
            logger.info(f"[LLM CONFIGURATION]:")
            logger.info(f"  Model: {self.supervisor_model_name}")
            logger.info(f"  Temperature: {self.supervisor_temperature}")
            logger.info(f"  Max Tokens: {self.supervisor_max_tokens}")
            if self.supervisor_tools:
                tool_names = [tool.name if hasattr(tool, 'name') else str(tool.__class__.__name__) for tool in self.supervisor_tools]
                logger.info(f"  Tools: {', '.join(tool_names)}")
            if self.supervisor_pydantic_model:
                output_fields = list(self.supervisor_output_fields.keys()) if hasattr(self, 'supervisor_output_fields') else []
                logger.info(f"  Structured Output: {', '.join(output_fields)}")
            logger.info(f"{separator}\n")

    def _log_node_input_output(self, node_name: str, input_data: Any, output_data: Any, node_type: str = "NODE"):
        """
        Logs structured input and output for a node.
        
        Args:
            node_name (str): Name of the node
            input_data (Any): Input data to the node
            output_data (Any): Output data from the node
            node_type (str): Type of node (SUPERVISOR, WORKER, etc.)
        """
        separator = "=" * 80
        
        # Format input
        if isinstance(input_data, dict):
            input_str = json.dumps(input_data, indent=2, default=str)
        elif hasattr(input_data, 'content'):
            input_str = str(input_data.content)
        else:
            input_str = str(input_data)
        
        # Format output
        if isinstance(output_data, dict):
            output_str = json.dumps(output_data, indent=2, default=str)
        elif hasattr(output_data, 'content'):
            output_str = str(output_data.content)
        else:
            output_str = str(output_data)
        
        # Console output with colors (full, no truncation)
        print(Style.BRIGHT + Fore.BLUE + f"\n{separator}")
        print(Fore.CYAN + f"{node_type}: {node_name}")
        print(Style.BRIGHT + Fore.BLUE + f"{separator}")
        print(Fore.YELLOW + "\n[INPUT]:")
        print(Fore.WHITE + input_str)
        print(Fore.YELLOW + "\n[OUTPUT]:")
        print(Fore.WHITE + output_str)
        print(Style.BRIGHT + Fore.BLUE + f"{separator}\n")
        
        # File logging (if enabled)
        if self.enable_file_logging:
            logger.info(f"\n{separator}")
            logger.info(f"{node_type}: {node_name}")
            logger.info(f"{separator}")
            logger.info(f"[INPUT]:\n{input_str}")
            logger.info(f"[OUTPUT]:\n{output_str}")
            logger.info(f"{separator}\n")

    def _log_info(self, message: str):
        """Log info message to both console and file."""
        logger.info(message)
        print(Fore.GREEN + f"[INFO] {message}")

    def _log_error(self, message: str):
        """Log error message to both console and file."""
        logger.error(message)
        print(Fore.RED + f"[ERROR] {message}")

    def _log_warning(self, message: str):
        """Log warning message to both console and file."""
        logger.warning(message)
        print(Fore.YELLOW + f"[WARNING] {message}")

    def _parse_supervisor_input_variables(self):
        """
        Parse the input_variables metadata for supervisor.
        """
        try:
            supervisor_input_vars = self.supervisor_config.get("input_variables", [])
            self.supervisor_input_variables = self._parse_literal(supervisor_input_vars, [])
            
            # Store as a list of variable definitions
            if not isinstance(self.supervisor_input_variables, list):
                self.supervisor_input_variables = []
            
            logger.debug(f"Parsed supervisor input variables: {len(self.supervisor_input_variables)}")
        except (ValueError, TypeError) as e:
            logger.debug(f"Failed to parse supervisor input variables: {str(e)}")
            self.supervisor_input_variables = []
    
    def _parse_supervisor_structured_output(self):
        """
        Parse the outputType metadata for supervisor into a dictionary of field definitions.
        """
        try:
            self.supervisor_output_type = self._parse_literal(self.supervisor_config.get("outputType", "[]"), [])
            self.supervisor_output_fields = {}
            print(f"Supervisor output type: {self.supervisor_output_type}")
            for field in self.supervisor_output_type:
                self.supervisor_output_fields[field["outputKey"]] = {
                    "type": field["outputKeyType"],
                    "description": field["outputDescription"]
                }
        except (ValueError, TypeError) as e:
            logger.debug(f"Failed to parse supervisor output structure: {str(e)}")
            self.supervisor_output_fields = {}
    
    def _create_supervisor_pydantic_model(self):
        """
        Dynamically create a Pydantic class for supervisor structured output.
        """
        try:
            self.supervisor_pydantic_model = None
            
            if self.supervisor_output_fields:
                # Type mapping for string types to Python types
                type_mapping = {
                    "str": str,
                    "int": int,
                    "float": float,
                    "bool": bool,
                    "list": List[str],  # Default list type - list of strings
                    "dict": Dict[str, Any],
                }
                
                field_definitions = {}
                for field_name, field_info in self.supervisor_output_fields.items():
                    field_type = field_info['type']
                    
                    # Convert string type to actual Python type
                    if isinstance(field_type, str):
                        # Check if it's a list type specification like "list[str]" or "list"
                        if field_type.lower() == "list":
                            # Default to List[str] for OpenAI structured output compatibility
                            python_type = List[str]
                        elif field_type.lower().startswith("list["):
                            # Handle list[type] format if needed in future
                            python_type = List[str]  # Default to List[str] for now
                        else:
                            # Map other string types
                            python_type = type_mapping.get(field_type.lower(), str)
                    else:
                        # Already a Python type
                        python_type = field_type
                    
                    field_definitions[field_name] = (
                        python_type,
                        Field(description=field_info['description'])
                    )
                
                self.supervisor_pydantic_model = create_model(
                    'SupervisorOutputFormat',
                    __doc__="Dynamically generated Pydantic model for supervisor output.",
                    **field_definitions
                )
                logger.debug(f"Created supervisor Pydantic model with fields: {list(self.supervisor_output_fields.keys())}")
        except Exception as e:
            logger.error(f"Failed to create supervisor Pydantic model: {str(e)}")
    
    def _configure_supervisor_tools(self):
        """
        Configures the supervisor's tools based on the provided metadata.
        """
        tools_config = self._parse_literal(self.supervisor_config.get("tools", "[]"), [])
        self.supervisor_tools = []
        
        for tool in tools_config:
            if not tool:
                continue
                
            try:
                if isinstance(tool, BaseTool):
                    self.supervisor_tools.append(tool)
                    logger.debug(f"Loaded supervisor tool: {tool.__class__.__name__}")
                elif isinstance(tool, str):
                    module_path = f"hub.core.agenttools.{tool}"
                    module = __import__(module_path, fromlist=[tool])
                    tool_class = getattr(module, tool)
                    
                    if isinstance(tool_class, BaseTool):
                        tool_instance = tool_class
                    elif isinstance(tool_class, type) and issubclass(tool_class, BaseTool):
                        tool_instance = tool_class()
                    else:
                        raise ValueError(f"{tool} is not a valid tool class")
                    
                    self.supervisor_tools.append(tool_instance)
                    logger.debug(f"Loaded supervisor tool: {tool} -> {tool_instance.__class__.__name__}")
                elif callable(tool) and hasattr(tool, '_run'):
                    self.supervisor_tools.append(tool)
                    logger.debug(f"Loaded supervisor tool function: {tool.__name__}")
                else:
                    logger.warning(f"Skipping invalid supervisor tool: {type(tool)}")
            except Exception as e:
                logger.error(f"Failed to load supervisor tool {tool}: {str(e)}")
    
    def _configure_supervisor_llm(self):
        """
        Configures the LLM for the supervisor agent.
        """
        try:
            # Extract supervisor LLM parameters
            if isinstance(self.supervisor_config.get("model"), dict):
                self.supervisor_model_name = self.supervisor_config["model"].get("input", "gpt-4o")
            else:
                self.supervisor_model_name = self.supervisor_config.get("model", "gpt-4o")
            
            self.supervisor_temperature = self.supervisor_config.get("temperature", 0)
            self.supervisor_max_tokens = self.supervisor_config.get("tokens", 3500)
            self.supervisor_system_prompt = self.supervisor_config.get(
                "system_prompt", 
                "You are a supervisor agent that routes tasks to specialized worker agents."
            )
            
            # Parse rules
            supervisor_rules = self._parse_literal(self.supervisor_config.get("rules", "[]"), [])
            if supervisor_rules:
                for rule in supervisor_rules:
                    self.supervisor_system_prompt += f"\n{rule['rulename']}: {rule['ruleDescription']}"
            
            # Add input variables to supervisor prompt
            if hasattr(self, 'supervisor_input_variables') and self.supervisor_input_variables:
                input_var_descriptions = []
                for var_def in self.supervisor_input_variables:
                    if isinstance(var_def, dict) and "name" in var_def:
                        var_name = var_def["name"]
                        var_default = var_def.get("input", "")
                        var_description = var_def.get("description", var_def.get("inputDescription", ""))
                        
                        var_info = f"- {var_name}"
                        if var_description:
                            var_info += f": {var_description}"
                        if var_default:
                            var_info += f" (default: {var_default})"
                        input_var_descriptions.append(var_info)
                
                if input_var_descriptions:
                    self.supervisor_system_prompt += "\n\nAvailable input variables:\n" + "\n".join(input_var_descriptions)
            
            # Add worker agent descriptions to supervisor prompt
            worker_descriptions = []
            for worker in self.workers_config:
                worker_name = worker.get("name", "unknown")
                worker_desc = worker.get("description", worker.get("system_prompt", ""))
                worker_descriptions.append(f"- {worker_name}: {worker_desc}")
            
            if worker_descriptions:
                self.supervisor_system_prompt += "\n\nAvailable worker agents:\n" + "\n".join(worker_descriptions)
                # Routing / response instruction
                # IMPORTANT: Even if no tools/structured output are configured, we still allow DIRECT responses.
                # This is required for chit-chat flows where the supervisor should reply without invoking workers.
                worker_names = [w.get("name", "unknown") for w in self.workers_config]
                
                self.supervisor_system_prompt += (
                    "\n\nRouting and response rules:\n"
                    "1. If the message is simple chit-chat (greetings, small talk), respond directly in a friendly tone.\n"
                    "2. To route to a worker agent, start your response with the worker name followed by a colon, then provide specific instructions or context.\n"
                    f"   Available workers: {', '.join(worker_names)}\n"
                    "   Format: '<WorkerName>: <specific instructions for this worker>'\n"
                    "   Example: 'WorkerName: [task description and any required context]'\n"
                    "3. CRITICAL: Before routing, check which workers have already completed their tasks. NEVER route to a worker that has already provided output.\n"
                    "4. IMPORTANT: Workers do NOT have access to other workers' outputs. You must explicitly include any relevant information from previous workers in your routing instructions.\n"
                    "5. If you already have enough information to answer, respond directly with the final answer.\n"
                    "6. Avoid routing to workers repeatedly without progress; if workers have responded, move to the next worker in sequence or synthesize and answer."
                )
            
            # Create a thread-safe copy of config to avoid race conditions
            llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
            llm_config['deployment_name'] = self.supervisor_model_name
            llm_config['model_name'] = self.supervisor_model_name
            llm_config['llm_kwargs']['temperature'] = self.supervisor_temperature
            llm_config['llm_kwargs']['max_tokens'] = self.supervisor_max_tokens
            
            # Initialize supervisor LLM
            user_param = None
            if self.user_id and hasattr(self.user_id, 'id'):
                user_param = self.user_id
            
            self.supervisor_llm = get_llm_instance(user_param, LLM_METHOD, **llm_config)
            
            if self.supervisor_llm is None:
                raise ValueError("Failed to initialize supervisor LLM")
            
            # Bind tools to supervisor LLM if tools are configured
            if self.supervisor_tools:
                self.supervisor_llm = self.supervisor_llm.bind_tools(self.supervisor_tools)
            
            # Configure structured output LLM if structured output is configured
            if self.supervisor_pydantic_model:
                original_api_version = os.environ.get("OPENAI_API_VERSION")
                os.environ["OPENAI_API_VERSION"] = "2024-08-01-preview"
                
                try:
                    self.supervisor_llm_for_response = get_llm_instance(user_param, LLM_METHOD, **llm_config)
                    if self.supervisor_llm_for_response is None:
                        raise ValueError("Failed to initialize supervisor LLM for structured output")
                    self.supervisor_llm_with_structured_output = self.supervisor_llm_for_response.with_structured_output(self.supervisor_pydantic_model)
                finally:
                    if original_api_version:
                        os.environ["OPENAI_API_VERSION"] = original_api_version
                    elif "OPENAI_API_VERSION" in os.environ:
                        del os.environ["OPENAI_API_VERSION"]
            
            self._log_info(f"Supervisor LLM configured: {self.supervisor_model_name}")
            
        except Exception as e:
            self._log_error(f"Failed to configure supervisor LLM: {str(e)}")
            raise

    def _create_worker_agents_sync(self):
        """
        Creates worker agent instances from the configuration (synchronous version).
        Use this when MCP tools are not needed.
        """
        for worker_config in self.workers_config:
            try:
                worker_name = worker_config.get("name")
                if not worker_name:
                    self._log_warning("Worker agent missing 'name', skipping...")
                    continue
                
                # Prepare metadata for SkeletonGraphAgent
                worker_metadata = {
                    "model": worker_config.get("model", {"input": "gpt-4o"}),
                    "temperature": worker_config.get("temperature", 0),
                    "tokens": worker_config.get("tokens", 3500),
                    "system_prompt": worker_config.get("system_prompt", f"You are a {worker_name} agent."),
                    "rules": worker_config.get("rules", []),
                    "tools": worker_config.get("tools", []),
                    "outputType": worker_config.get("outputType", []),
                    "input_variables": worker_config.get("input_variables", []),
                    "user_id": self.user_id,
                    "use_mcp_tools": False
                }
                
                # Create worker agent instance (synchronous)
                worker_agent = SkeletonGraphAgent(worker_metadata)
                self.worker_agents[worker_name] = worker_agent
                
                self._log_info(f"Created worker agent: {worker_name}")
                
            except Exception as e:
                self._log_error(f"Failed to create worker agent {worker_config.get('name', 'unknown')}: {str(e)}")
                continue

    async def _create_worker_agents_async(self):
        """
        Creates worker agent instances from the configuration (asynchronous version).
        Use this when MCP tools are needed.
        """
        for worker_config in self.workers_config:
            try:
                worker_name = worker_config.get("name")
                if not worker_name:
                    self._log_warning("Worker agent missing 'name', skipping...")
                    continue
                
                # Prepare metadata for SkeletonGraphAgent
                worker_metadata = {
                    "model": worker_config.get("model", {"input": "gpt-4o"}),
                    "temperature": worker_config.get("temperature", 0),
                    "tokens": worker_config.get("tokens", 3500),
                    "system_prompt": worker_config.get("system_prompt", f"You are a {worker_name} agent."),
                    "rules": worker_config.get("rules", []),
                    "tools": worker_config.get("tools", []),
                    "outputType": worker_config.get("outputType", []),
                    "input_variables": worker_config.get("input_variables", []),
                    "user_id": self.user_id,
                    "use_mcp_tools": worker_config.get("use_mcp_tools", True),  # Default to True for async creation
                    "mcp_tools": worker_config.get("mcp_tools", [])  # Optional: list of MCP tool names to include
                }
                
                # Create worker agent instance (asynchronous - supports MCP tools)
                worker_agent = await SkeletonGraphAgent.create(worker_metadata)
                self.worker_agents[worker_name] = worker_agent
                
                self._log_info(f"Created worker agent (async): {worker_name}")
                
            except Exception as e:
                self._log_error(f"Failed to create worker agent {worker_config.get('name', 'unknown')}: {str(e)}")
                continue

    def _build_supervisor_graph(self):
        """
        Builds the supervisor graph using LangGraph.
        """
        try:
            # Initialize the state graph
            self.graph = StateGraph(SupervisorState)
            
            # Add supervisor node
            self.graph.add_node("supervisor", self._supervisor_node)
            
            # Add supervisor tools node if tools are configured
            if self.supervisor_tools:
                self.graph.add_node("supervisor_tools", self._supervisor_tools_node)
            
            # Add supervisor respond node if structured output is configured
            if self.supervisor_pydantic_model:
                self.graph.add_node("supervisor_respond", self._supervisor_respond_node)
            
            # Add worker agent nodes
            for worker_name in self.worker_agents.keys():
                self.graph.add_node(worker_name, self._create_worker_node(worker_name))
            
            # Set entry point
            self.graph.set_entry_point("supervisor")
            
            # Build routing map
            routing_map = {worker_name: worker_name for worker_name in self.worker_agents.keys()}
            routing_map["FINISH"] = END
            
            # Add conditional edges from supervisor based on configuration
            if self.supervisor_pydantic_model and self.supervisor_tools:
                # Supervisor can use tools, respond with structured output, or route to workers
                self.graph.add_conditional_edges(
                    "supervisor",
                    self._supervisor_should_continue,
                    {
                        "continue": "supervisor_tools",
                        "respond": "supervisor_respond",
                        **{worker_name: worker_name for worker_name in self.worker_agents.keys()},
                        "finish": END
                    }
                )
            elif self.supervisor_tools:
                # Supervisor can use tools or route to workers
                self.graph.add_conditional_edges(
                    "supervisor",
                    self._supervisor_should_continue,
                    {
                        "continue": "supervisor_tools",
                        **{worker_name: worker_name for worker_name in self.worker_agents.keys()},
                        "finish": END
                    }
                )
            elif self.supervisor_pydantic_model:
                # Supervisor can respond with structured output or route to workers
                self.graph.add_conditional_edges(
                    "supervisor",
                    self._supervisor_should_continue,
                    {
                        "respond": "supervisor_respond",
                        **{worker_name: worker_name for worker_name in self.worker_agents.keys()},
                        "finish": END
                    }
                )
            else:
                # Original behavior: supervisor only routes to workers
                self.graph.add_conditional_edges(
                    "supervisor",
                    self._route_to_worker,
                    routing_map
                )
            
            # Add edges from supervisor_tools back to supervisor
            if self.supervisor_tools:
                self.graph.add_edge("supervisor_tools", "supervisor")
            
            # Add edges from supervisor_respond to END
            if self.supervisor_pydantic_model:
                self.graph.add_edge("supervisor_respond", END)
            
            # Add edges from workers back to supervisor (for multi-step workflows)
            for worker_name in self.worker_agents.keys():
                self.graph.add_edge(worker_name, "supervisor")
            
            # Compile the graph
            # Note: LangGraph has a default recursion limit of 25
            # We rely on our stop conditions in _supervisor_should_continue to finish before hitting the limit
            self.workflow = self.graph.compile()
            
            self._log_info("Supervisor graph built successfully")
            
        except Exception as e:
            self._log_error(f"Failed to build supervisor graph: {str(e)}")
            raise

    def _is_routing_prompt(self, content: str) -> bool:
        """
        Checks if a message content is a routing prompt (internal supervisor message).
        These should be filtered out when looking for the original user message.
        """
        if not content:
            return False
        content_lower = content.lower().strip()
        routing_indicators = [
            "decide whether to respond directly",
            "available worker agents:",
            "if a worker should handle it:",
            "if you can answer now (including chit-chat):",
            "worker agents that have already responded:",
            "workers that have not been used yet:",
            "workers that still need to process:",
            "current iteration:",
            "=== supervisor decision required ===",
            "=== worker agent outputs ===",
            "=== instructions ===",
            "=== end of worker outputs ===",
            "analyze the request and route to",
            "synthesize the worker outputs",
            "all workers have completed",
        ]
        return any(indicator in content_lower for indicator in routing_indicators)

    async def _supervisor_node(self, state: SupervisorState) -> SupervisorState:
        """
        The supervisor node that analyzes the request and routes to appropriate worker (async).
        Can also use tools or respond with structured output if configured.
        """
        messages = state.get('messages', [])
        
        # Prepare input for logging
        input_data = {
            "messages": [{"type": type(msg).__name__, "content": getattr(msg, 'content', str(msg))[:200]} for msg in messages[-3:]],  # Last 3 messages
            "input_variables": state.get("input_variables", {}),
            "iteration_count": state.get("iteration_count", 0)
        }
        
        # Validate and clean messages: ensure AIMessages with tool_calls have corresponding ToolMessages
        messages = self._validate_message_chain(messages)
        
        # Add system message if not present (at the beginning)
        if not messages or not any(isinstance(msg, SystemMessage) for msg in messages):
            messages = [SystemMessage(content=self.supervisor_system_prompt)] + messages
        
        # Get the ORIGINAL user message (skip routing prompts and empty messages)
        # This is crucial to prevent nesting of routing prompts
        original_user_message = None
        for msg in messages:  # Search from beginning to find the first real user message
            if isinstance(msg, HumanMessage):
                content = msg.content.strip() if msg.content else ""
                # Skip empty messages, placeholders, and routing prompts
                if content and content != "No user input provided." and not self._is_routing_prompt(content):
                    original_user_message = msg
                    break  # Take the first real user message
        
        # Add context about worker responses if available
        agent_responses = state.get("agent_responses", {})
        iteration_count = state.get("iteration_count", 0)
        
        # Build context message about worker responses - include FULL outputs
        context_parts = []
        responded_workers = set(agent_responses.keys()) if agent_responses else set()
        pending_workers = set(self.worker_agents.keys()) - responded_workers
        
        if agent_responses:
            context_parts.append("\n\n=== WORKER AGENT OUTPUTS ===")
            for agent_name, agent_data in agent_responses.items():
                context_parts.append(f"\n--- {agent_name} Agent Output ---")
                if agent_data.get("response"):
                    resp = agent_data["response"]
                    if isinstance(resp, dict):
                        # Format dict response nicely
                        for key, value in resp.items():
                            context_parts.append(f"{key}: {value}")
                    else:
                        # Include full response (not truncated)
                        context_parts.append(str(resp))
                else:
                    context_parts.append("(No structured response)")
            context_parts.append("\n=== END OF WORKER OUTPUTS ===")
            
            # Add information about pending workers
            if pending_workers:
                context_parts.append(f"\n\nWorkers that have NOT been used yet: {', '.join(pending_workers)}")
        
        if iteration_count > 0:
            context_parts.append(f"\n\nCurrent iteration: {iteration_count} of {self.max_iterations}")
            if iteration_count >= self.max_iterations - 2:
                context_parts.append("WARNING: Approaching iteration limit. Consider finishing soon.")
        
        context_message = "".join(context_parts) if context_parts else ""
        
        # Prepare messages for LLM call
        input_variables = state.get("input_variables", {})
        
        # IMPORTANT: Remove ALL previous routing prompts to prevent nesting
        # Keep only: SystemMessage, original user message, and AI responses (for context)
        clean_messages = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                clean_messages.append(msg)
            elif isinstance(msg, AIMessage):
                # Keep AI messages for conversation context
                clean_messages.append(msg)
            elif isinstance(msg, ToolMessage):
                # Keep tool messages for tool call chains
                clean_messages.append(msg)
            elif isinstance(msg, HumanMessage):
                content = msg.content.strip() if msg.content else ""
                # Only keep non-routing-prompt human messages
                if content and not self._is_routing_prompt(content):
                    clean_messages.append(msg)
        
        routing_messages = clean_messages
        
        # If supervisor has tools or structured output, let it decide what to do.
        # Otherwise, provide an explicit prompt that allows either routing OR direct response.
        if not self.supervisor_tools and not self.supervisor_pydantic_model:
            # Build user request string - use original user message, not routing prompts
            user_request_parts = []
            if original_user_message and original_user_message.content and original_user_message.content.strip():
                user_content = original_user_message.content.strip()
                if user_content and user_content != "No user input provided.":
                    user_request_parts.append(user_content)
            
            if input_variables:
                # Format input variables as a readable string
                input_var_str = ", ".join([f"{k}: {v}" for k, v in input_variables.items() if v])
                if input_var_str:
                    user_request_parts.append(f"Input variables: {input_var_str}")
            
            user_request = "\n".join(user_request_parts) if user_request_parts else "No user input provided."
            
            # Build a clean, non-nested routing prompt with dynamic instructions
            # based on which workers have/haven't responded
            instructions = []
            instructions.append("=== INSTRUCTIONS ===")
            
            if not agent_responses:
                # No workers have responded yet - route to appropriate worker
                instructions.append("- Analyze the request and route to the appropriate worker agent.")
                instructions.append("- To route, respond with: 'WorkerName: [specific instructions for this worker]'")
                instructions.append("- For simple chit-chat, respond directly without routing.")
            elif pending_workers:
                # Some workers responded, some haven't - suggest routing to pending workers
                instructions.append(f"- Workers that have ALREADY completed: {', '.join(responded_workers)}")
                instructions.append(f"- Workers that still need to process: {', '.join(pending_workers)}")
                instructions.append("- CRITICAL: Do NOT route to any worker that has already completed. Only route to workers listed in 'still need to process'.")
                instructions.append("- IMPORTANT: Workers do NOT have access to other workers' outputs.")
                instructions.append("- To route to a pending worker, respond with: 'WorkerName: [instructions INCLUDING any relevant output from previous workers]'")
                instructions.append("- You must explicitly include any content that the next worker needs to process.")
                instructions.append("- If you have all the information needed, synthesize the outputs into a final answer.")
            else:
                # All workers have responded - synthesize the final answer
                instructions.append("- All workers have completed their tasks.")
                instructions.append("- Synthesize the worker outputs above into a clear, final answer for the user.")
            
            routing_prompt = (
                "=== SUPERVISOR DECISION REQUIRED ===\n\n"
                f"User Request: {user_request}\n\n"
                f"Available Worker Agents: {', '.join(self.worker_agents.keys())}"
                f"{context_message}\n\n"
                + "\n".join(instructions)
            )
            
            # Add the routing prompt as a single consolidated message
            routing_messages.append(HumanMessage(content=routing_prompt))
        else:
            # Let supervisor decide (it can use tools, respond, or route)
            # Add context about worker responses
            if context_message:
                routing_messages.append(HumanMessage(content=context_message))
            # Add input variables if present (append after context, not in the middle of tool call chain)
            if input_variables:
                # Check if last message is a ToolMessage - if so, input variables are already handled
                if not (routing_messages and isinstance(routing_messages[-1], ToolMessage)):
                    # Only add input variables message if there's no user message or if user message is empty
                    if not original_user_message or not (original_user_message.content and original_user_message.content.strip()):
                        input_message = HumanMessage(content=json.dumps(input_variables))
                        routing_messages.append(input_message)
        
        # Validate messages before sending to LLM
        routing_messages = self._validate_message_chain(routing_messages)
        
        # Log supervisor processing in the same format as worker agents
        self._log_agent_processing(routing_messages, has_tools=bool(self.supervisor_tools), node_type="SUPERVISOR")
        
        # Get response from supervisor LLM (async)
        response = await self.supervisor_llm.ainvoke(routing_messages)
        
        # Check if supervisor wants to use tools
        has_tool_calls = hasattr(response, 'tool_calls') and response.tool_calls
        
        # Extract agent name from response (if routing)
        if not has_tool_calls:
            next_agent = self._extract_agent_name(response.content, list(self.worker_agents.keys()))
        else:
            next_agent = None  # Will be handled by _supervisor_should_continue

        # Direct response mode (important when no structured output is configured):
        # If the supervisor didn't pick a worker (and isn't explicitly finishing), treat the content as the final answer.
        final_response = state.get("final_response")
        if not has_tool_calls and not self.supervisor_tools and not self.supervisor_pydantic_model:
            if next_agent is None:
                # Supervisor produced a direct answer; finish the workflow and persist it.
                final_response = response.content
                next_agent = "FINISH"
        
        # Note: Supervisor processing is already logged above using _log_agent_processing
        # which matches the worker agent format. The detailed input/output log is kept for debugging.
        # Prepare output for logging (optional detailed log)
        output_data = {
            "routing_decision": next_agent if not has_tool_calls else "TOOLS",
            "supervisor_response": response.content[:500] if hasattr(response, 'content') else str(response),
            "tool_calls": len(response.tool_calls) if has_tool_calls else 0,
            "available_agents": list(self.worker_agents.keys())
        }
        
        # Optional: Log detailed input and output for debugging (can be removed if not needed)
        # self._log_node_input_output("supervisor", input_data, output_data, "SUPERVISOR")
        
        # Prepare messages for state update
        # Keep routing_messages + response for supervisor context, but workers will filter these out
        updated_messages = routing_messages + [response]
        
        # Add response to the validated routing_messages (not the original messages)
        # This ensures the message chain remains valid
        return {
            "messages": updated_messages,
            "input_variables": state.get("input_variables", {}),
            "next_agent": next_agent,
            "final_response": final_response,
            "agent_responses": state.get("agent_responses", {}),
            "iteration_count": state.get("iteration_count", 0) + 1
        }
    
    def _supervisor_should_continue(self, state: SupervisorState) -> str:
        """
        Determines what the supervisor should do next: use tools, respond with structured output, route to worker, or finish.
        """
        messages = state.get("messages", [])
        if not messages:
            return "finish"
        
        # Find the last AIMessage (which might have tool_calls)
        # ToolMessages come after AIMessages with tool_calls
        last_ai_message = None
        for msg in reversed(messages):
            if isinstance(msg, AIMessage):
                last_ai_message = msg
                break
        
        last_message = messages[-1]
        iteration_count = state.get("iteration_count", 0)
        agent_responses = state.get("agent_responses", {})
        
        # Check iteration count - be more aggressive about stopping
        if iteration_count >= self.max_iterations:
            if self.supervisor_pydantic_model:
                return "respond"
            return "finish"
        
        # Early completion detection: If we have worker responses, be more aggressive about finishing
        if agent_responses:
            # If we have responses from workers, check if we should finish
            if self.supervisor_pydantic_model:
                # With structured output, finish after workers respond (unless explicitly routing)
                response_content = last_message.content.lower() if hasattr(last_message, 'content') else ""
                agent_mentioned = any(agent_name.lower() in response_content for agent_name in self.worker_agents.keys())
                # If iteration count is reasonable and no agent mentioned, respond with structured output
                if iteration_count >= 2 and not agent_mentioned:
                    return "respond"
                # If we've done multiple iterations with worker responses, finish
                if iteration_count >= max(4, self.max_iterations // 2):
                    return "respond"
            elif iteration_count >= max(3, self.max_iterations // 2):
                # Without structured output, finish after reasonable iterations with worker responses
                return "finish"
        
        # Check if supervisor wants to use tools
        # Check the last AIMessage for tool_calls (not the last message which might be a ToolMessage)
        message_to_check = last_ai_message if last_ai_message else last_message
        if hasattr(message_to_check, 'tool_calls') and message_to_check.tool_calls:
            # Check if tool calls have already been responded to
            tool_call_ids = set()
            for tool_call in message_to_check.tool_calls:
                if isinstance(tool_call, dict):
                    tool_call_id = tool_call.get('id', '')
                else:
                    tool_call_id = getattr(tool_call, 'id', '')
                if tool_call_id:
                    tool_call_ids.add(tool_call_id)
            
            # Check if we already have tool messages for these IDs
            existing_tool_call_ids = set()
            for msg in messages:
                if isinstance(msg, ToolMessage) and hasattr(msg, 'tool_call_id'):
                    existing_tool_call_ids.add(msg.tool_call_id)
            
            # If all tool calls already have responses, don't route to tools again
            if tool_call_ids.issubset(existing_tool_call_ids):
                # Tool calls already responded to, continue with normal flow
                pass  # Fall through to next checks
            else:
                # Limit tool usage - if we've used tools multiple times without routing, finish
                tool_usage_count = sum(1 for msg in messages[-5:] if hasattr(msg, 'tool_calls') and msg.tool_calls)
                if tool_usage_count >= 3 and iteration_count >= 5:
                    # Too many tool calls without progress, finish
                    if self.supervisor_pydantic_model:
                        return "respond"
                    return "finish"
                return "continue"  # Go to supervisor_tools
        
        # Check for routing decision first (before checking structured output)
        next_agent = state.get("next_agent")
        
        # CRITICAL: Prevent routing to agents that have already completed
        if next_agent and next_agent in self.worker_agents:
            # If this agent has already responded, NEVER route to it again
            if next_agent in agent_responses:
                # Agent already completed - move to next agent or finish
                self._log_warning(f"Attempted to route to '{next_agent}' which has already completed. Preventing re-routing.")
                # Check if there are other pending workers
                responded_workers_set = set(agent_responses.keys()) if agent_responses else set()
                pending_workers_set = set(self.worker_agents.keys()) - responded_workers_set
                if pending_workers_set:
                    # There are other workers - let supervisor decide next step
                    return "continue"  # Go back to supervisor to choose next agent
                # No other workers - finish
                if self.supervisor_pydantic_model:
                    return "respond"
                return "finish"
            
            # Check if we've already routed to this agent recently (even if no response yet)
            recent_routes = []
            for msg in messages[-10:]:
                if isinstance(msg, AIMessage) and hasattr(msg, 'content'):
                    for agent_name in self.worker_agents.keys():
                        if agent_name.lower() in msg.content.lower():
                            recent_routes.append(agent_name)
            
            # If we've routed to this agent multiple times and it has already responded, don't route again
            if recent_routes.count(next_agent) >= 2 and next_agent in agent_responses:
                # Agent already responded, don't route again
                if self.supervisor_pydantic_model:
                    return "respond"
                return "finish"
            
            return next_agent
        
        # Check for finish
        if next_agent == "FINISH":
            return "finish"
        
        # Check if we should respond with structured output
        # This happens when supervisor has structured output configured and no tool calls
        if self.supervisor_pydantic_model:
            # If supervisor's response doesn't mention routing to an agent, respond with structured output
            # Use last_ai_message if available, otherwise last_message
            msg_for_content = last_ai_message if last_ai_message else last_message
            response_content = msg_for_content.content.lower() if hasattr(msg_for_content, 'content') else ""
            agent_mentioned = any(agent_name.lower() in response_content for agent_name in self.worker_agents.keys())
            
            if not agent_mentioned:
                # Check if supervisor wants to finish or respond
                if "finish" in response_content or "complete" in response_content or "done" in response_content:
                    return "respond"  # Use structured output for final response
                # If we have worker responses and supervisor isn't routing, respond
                if agent_responses and iteration_count >= 2:
                    return "respond"
        
        # If no clear decision, check if supervisor mentioned an agent in the response
        if not next_agent:
            # Use last_ai_message if available, otherwise last_message
            msg_for_content = last_ai_message if last_ai_message else last_message
            response_content = msg_for_content.content.lower() if hasattr(msg_for_content, 'content') else ""
            for agent_name in self.worker_agents.keys():
                if agent_name.lower() in response_content:
                    # CRITICAL: Never route to an agent that has already completed
                    if agent_name in agent_responses:
                        # Agent already responded, skip it and check for other agents
                        self._log_warning(f"Supervisor mentioned '{agent_name}' which has already completed. Skipping.")
                        continue
                    # Agent hasn't completed yet, route to it
                    return agent_name
        
        # If we have worker responses and no clear next step, finish
        if agent_responses and iteration_count >= 2:
            if self.supervisor_pydantic_model:
                return "respond"
            return "finish"
        
        # Default: finish
        return "finish"
    
    async def _supervisor_tools_node(self, state: SupervisorState) -> SupervisorState:
        """
        Supervisor tools node that executes tools for the supervisor.
        """
        last_message = state["messages"][-1]
        
        if not (hasattr(last_message, 'tool_calls') and last_message.tool_calls):
            return state
        
        # Log tool calls
        print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 80}")
        print(Fore.MAGENTA + "SUPERVISOR TOOL CALLS:")
        for tool_call in last_message.tool_calls:
            # Handle both dict and object formats
            if isinstance(tool_call, dict):
                tool_name = tool_call.get('name', 'Unknown')
                tool_args = tool_call.get('args', {})
            else:
                tool_name = getattr(tool_call, 'name', 'Unknown')
                tool_args = getattr(tool_call, 'args', {})
            print(Fore.YELLOW + f"  → Calling tool: {Fore.GREEN}{tool_name}")
            print(Fore.YELLOW + f"    Arguments: {Fore.WHITE}{json.dumps(tool_args, indent=2)}")
        print(Style.BRIGHT + Fore.CYAN + f"{'=' * 80}\n")
        
        # Create tool lookup map
        tool_map = {tool.name: tool for tool in self.supervisor_tools if hasattr(tool, 'name') and tool.name}
        
        # Execute each tool call
        tool_messages = []
        for tool_call in last_message.tool_calls:
            # Handle both dict and object formats for tool_call
            if isinstance(tool_call, dict):
                tool_call_id = tool_call.get('id', '')
                tool_name = tool_call.get('name', 'Unknown')
                tool_args = tool_call.get('args', {})
            else:
                # Handle ToolCall object with attributes
                tool_call_id = getattr(tool_call, 'id', '')
                tool_name = getattr(tool_call, 'name', 'Unknown')
                tool_args = getattr(tool_call, 'args', {})
            
            # Ensure tool_call_id is a string
            if not tool_call_id:
                logger.warning(f"Tool call missing ID, generating one for tool: {tool_name}")
                import uuid
                tool_call_id = str(uuid.uuid4())
            
            tool = tool_map.get(tool_name)
            if not tool:
                error_msg = f"Tool '{tool_name}' not found. Available: {list(tool_map.keys())}"
                logger.error(error_msg)
                tool_messages.append(ToolMessage(content=error_msg, tool_call_id=tool_call_id))
                continue
            
            try:
                # Execute tool (support both sync and async)
                if asyncio.iscoroutinefunction(tool._run):
                    tool_result = await tool._run(**tool_args)
                else:
                    tool_result = tool._run(**tool_args)
                
                tool_messages.append(ToolMessage(content=str(tool_result), tool_call_id=tool_call_id))
                
                # Log result
                display_result = str(tool_result)[:500] if len(str(tool_result)) > 500 else str(tool_result)
                print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 80}")
                print(Fore.MAGENTA + "SUPERVISOR TOOL EXECUTION RESULTS:")
                print(Fore.GREEN + f"  ✓ Tool: {Fore.YELLOW}{tool_name}")
                print(Fore.WHITE + f"    Result: {display_result}")
                if len(str(tool_result)) > 500:
                    print(Fore.WHITE + f"    ... (truncated, total length: {len(str(tool_result))} chars)")
                print(Style.BRIGHT + Fore.CYAN + f"{'=' * 80}\n")
            except Exception as e:
                error_msg = f"Error executing tool '{tool_name}': {str(e)}"
                logger.error(error_msg, exc_info=True)
                tool_messages.append(ToolMessage(content=error_msg, tool_call_id=tool_call_id))
                print(Style.BRIGHT + Fore.RED + f"SUPERVISOR TOOL ERROR: {error_msg}\n")
        
        return {
            "messages": state.get("messages", []) + tool_messages,
            "input_variables": state.get("input_variables", {}),
            "next_agent": state.get("next_agent"),
            "final_response": state.get("final_response"),
            "agent_responses": state.get("agent_responses", {}),
            "iteration_count": state.get("iteration_count", 0)
        }
    
    async def _supervisor_respond_node(self, state: SupervisorState) -> SupervisorState:
        """
        Supervisor respond node that generates structured output.
        """
        messages = state.get("messages", [])
        
        # Prepare input for logging
        input_data = {
            "messages": [{"type": type(msg).__name__, "content": getattr(msg, 'content', str(msg))[:200]} for msg in messages[-3:]],
            "input_variables": state.get("input_variables", {}),
            "iteration_count": state.get("iteration_count", 0)
        }
        
        # Use structured output LLM
        response = await self.supervisor_llm_with_structured_output.ainvoke(messages)
        
        # Create an AIMessage with the structured response
        ai_message = AIMessage(content=str(response))
        
        # Prepare structured output for logging
        structured_output = response.dict() if hasattr(response, 'dict') else str(response)
        output_data = {
            "structured_output": structured_output,
            "response_type": "structured_output"
        }
        
        # Log structured output to console
        print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 80}")
        print(Fore.MAGENTA + "SUPERVISOR STRUCTURED OUTPUT:")
        print(Fore.WHITE + json.dumps(structured_output, indent=2))
        print(Style.BRIGHT + Fore.CYAN + f"{'=' * 80}\n")
        
        # Log structured output to file
        self._log_node_input_output("supervisor_respond", input_data, output_data, "SUPERVISOR STRUCTURED OUTPUT")
        
        return {
            "messages": messages + [ai_message],
            "input_variables": state.get("input_variables", {}),
            "next_agent": "FINISH",
            "final_response": structured_output,
            "agent_responses": state.get("agent_responses", {}),
            "iteration_count": state.get("iteration_count", 0)
        }

    def _validate_message_chain(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """
        Validates and cleans the message chain to ensure AIMessages with tool_calls
        are immediately followed by ToolMessages for all tool_call_ids.
        
        OpenAI API requires that if an AIMessage has tool_calls, ALL tool_call_ids
        must have corresponding ToolMessages immediately following.
        
        Args:
            messages: List of messages to validate
            
        Returns:
            Validated list of messages with incomplete tool call chains removed
        """
        if not messages:
            return messages
        
        validated_messages = []
        i = 0
        
        while i < len(messages):
            msg = messages[i]
            
            # Check if this is an AIMessage with tool_calls
            if isinstance(msg, AIMessage) and hasattr(msg, 'tool_calls') and msg.tool_calls:
                # Collect all tool_call_ids from this AIMessage
                tool_call_ids = set()
                for tool_call in msg.tool_calls:
                    if isinstance(tool_call, dict):
                        tool_call_id = tool_call.get('id', '')
                    else:
                        tool_call_id = getattr(tool_call, 'id', '')
                    if tool_call_id:
                        tool_call_ids.add(tool_call_id)
                
                # Check if the next messages are ToolMessages for all these IDs
                if tool_call_ids:
                    # Look ahead to find ToolMessages
                    found_tool_call_ids = set()
                    j = i + 1
                    while j < len(messages) and isinstance(messages[j], ToolMessage):
                        tool_msg = messages[j]
                        if hasattr(tool_msg, 'tool_call_id') and tool_msg.tool_call_id:
                            found_tool_call_ids.add(tool_msg.tool_call_id)
                        j += 1
                    
                    # If all tool_call_ids have responses, include the AIMessage and ToolMessages
                    if tool_call_ids.issubset(found_tool_call_ids):
                        # All tool calls have responses - include everything up to the last ToolMessage
                        validated_messages.append(msg)
                        k = i + 1
                        while k < len(messages) and isinstance(messages[k], ToolMessage):
                            validated_messages.append(messages[k])
                            k += 1
                        i = k
                        continue
                    else:
                        # Not all tool calls have responses - stop here and don't include this AIMessage
                        # This prevents sending incomplete tool call chains to the LLM
                        missing_ids = tool_call_ids - found_tool_call_ids
                        logger.warning(f"Stopping message chain validation: AIMessage has incomplete tool calls. "
                                      f"Expected {len(tool_call_ids)} tool responses, "
                                      f"found {len(found_tool_call_ids)}. "
                                      f"Missing IDs: {missing_ids}")
                        # Return messages up to (but not including) this problematic AIMessage
                        break
            
            # For non-problematic messages, just add them
            validated_messages.append(msg)
            i += 1
        
        # Final check: ensure the last message is not an AIMessage with incomplete tool_calls
        if validated_messages:
            last_msg = validated_messages[-1]
            if isinstance(last_msg, AIMessage) and hasattr(last_msg, 'tool_calls') and last_msg.tool_calls:
                # This shouldn't happen if validation worked correctly, but double-check
                logger.warning("Last message in chain is AIMessage with tool_calls - this should not be sent to LLM")
                # Remove it to be safe
                validated_messages = validated_messages[:-1]
        
        return validated_messages

    def _extract_agent_name(self, response_content: str, available_agents: List[str]) -> Optional[str]:
        """
        Extracts the agent name from the supervisor's response.
        Handles the "WorkerName: [instructions]" format.
        Returns None if no agent name is found (indicating a direct response).
        """
        response_content = response_content.strip()
        response_lower = response_content.lower()
        
        # Check for FINISH
        if "finish" in response_lower or "complete" in response_lower or "done" in response_lower:
            # Only return FINISH if it's clearly a finish signal, not part of instructions
            if response_lower.startswith("finish") or response_lower == "done" or response_lower == "complete":
                return "FINISH"
        
        # Check for "WorkerName:" format at the start of response
        for agent_name in available_agents:
            prefix = f"{agent_name}:".lower()
            if response_lower.startswith(prefix):
                return agent_name
        
        # Check for exact match (just the worker name)
        for agent_name in available_agents:
            if response_lower == agent_name.lower():
                return agent_name
        
        # Check if response starts with agent name (with possible instructions after)
        for agent_name in available_agents:
            if response_lower.startswith(agent_name.lower()):
                # Check if it's followed by a space, colon, or newline (not just a partial match)
                remaining = response_content[len(agent_name):]
                if not remaining or remaining[0] in ' :\n':
                    return agent_name
        
        # Check for agent name mentioned anywhere in the response
        for agent_name in available_agents:
            if agent_name.lower() in response_lower:
                return agent_name
        
        # No routing decision found - this is expected when supervisor responds directly
        # Don't log a warning as this is normal behavior (e.g., chit-chat, direct answers)
        return None

    def _route_to_worker(self, state: SupervisorState) -> str:
        """
        Routes to the appropriate worker agent based on supervisor decision.
        Also checks iteration count to prevent infinite loops.
        """
        # Check iteration count
        iteration_count = state.get("iteration_count", 0)
        if iteration_count >= self.max_iterations:
            self._log_warning(f"Maximum iterations ({self.max_iterations}) reached. Finishing.")
            return "FINISH"
        
        next_agent = state.get("next_agent")
        
        if not next_agent or next_agent == "FINISH":
            return "FINISH"
        
        if next_agent in self.worker_agents:
            return next_agent
        
        # Default to FINISH if agent not found
        self._log_warning(f"Worker agent '{next_agent}' not found. Finishing.")
        return "FINISH"

    def _map_worker_input_variables(self, worker_name: str, supervisor_input_vars) -> list:
        """
        Maps supervisor input_variables to worker's input_variables.
        
        Args:
            worker_name: Name of the worker
            supervisor_input_vars: Dictionary or list of supervisor input variables (name -> value)
            
        Returns:
            List of input_variable dicts for the worker in format [{"name": str, "input": str}, ...]
        """
        # Convert supervisor_input_vars to dict if it's a list
        if isinstance(supervisor_input_vars, list):
            supervisor_input_vars = self._parse_input_variables(supervisor_input_vars)
        elif not isinstance(supervisor_input_vars, dict):
            supervisor_input_vars = {}
        
        # Get worker config
        worker_config = self.worker_configs.get(worker_name, {})
        worker_input_vars_config = worker_config.get("input_variables", [])
        
        if not worker_input_vars_config:
            return []
        
        # Map supervisor input_variables to worker input_variables
        mapped_input_vars = []
        for worker_var in worker_input_vars_config:
            var_name = worker_var.get("name")
            if not var_name:
                continue
            
            # Check if supervisor has this variable
            if var_name in supervisor_input_vars:
                # Use value from supervisor
                mapped_input_vars.append({
                    "name": var_name,
                    "input": supervisor_input_vars[var_name]
                })
            elif "input" in worker_var:
                # Use default value from worker config
                mapped_input_vars.append({
                    "name": var_name,
                    "input": worker_var["input"]
                })
            else:
                # Variable defined but no value available
                mapped_input_vars.append({
                    "name": var_name,
                    "input": ""
                })
        
        return mapped_input_vars

    def _create_worker_node(self, worker_name: str):
        """
        Creates a worker node function for the given worker agent.
        """
        async def worker_node(state: SupervisorState) -> SupervisorState:
            """
            Worker node that executes the worker agent (async).
            """
            worker_agent = self.worker_agents[worker_name]
            
            # Get messages from state
            messages = state.get('messages', [])
            
            # Get input variables from state
            input_variables = state.get("input_variables", {})
            
            # Map supervisor input_variables to worker's input_variables
            worker_input_variables = self._map_worker_input_variables(worker_name, input_variables)
            
            # Skip routing prompts, supervisor responses, and JSON input variable messages
            # Use the _is_routing_prompt helper to properly detect all routing prompt formats
            original_user_message = None
            for msg in messages:
                if isinstance(msg, HumanMessage):
                    content = msg.content if hasattr(msg, 'content') else str(msg)
                    content = content.strip() if content else ""
                    
                    # Skip empty messages, placeholders, JSON input variables, and routing prompts
                    if not content or content == "No user input provided.":
                        continue
                    
                    # Check if it's a routing prompt using the helper method
                    if self._is_routing_prompt(content):
                        continue
                    
                    # Skip JSON input variables
                    is_json_input_vars = (content.startswith("{") and 
                                         content.endswith("}") and 
                                         input_variables and
                                         any(key in content for key in input_variables.keys()))
                    if is_json_input_vars:
                        continue
                    
                    # Found a real user message
                    original_user_message = msg
                    break
            
            # Build the task message for this worker
            # IMPORTANT: Workers should NOT have access to other workers' outputs.
            # Only the supervisor has access to all child node outputs and decides what to pass.
            task_content = None
            
            # Get the original user request/topic
            original_request = None
            if original_user_message and original_user_message.content:
                user_content = original_user_message.content.strip()
                if user_content and not self._is_routing_prompt(user_content):
                    if not user_content.startswith("Input variables:"):
                        original_request = user_content
            
            # If no original request, build from input variables
            if not original_request and input_variables:
                var_items = list(input_variables.items())
                if len(var_items) == 1:
                    key, value = var_items[0]
                    original_request = str(value)
                else:
                    original_request = ", ".join([f"{k}: {v}" for k, v in var_items])
            
            # Check if the supervisor provided specific instructions for this worker
            # Look for the last supervisor AIMessage before routing to this worker
            # The supervisor should use format: "WorkerName: [instructions]"
            supervisor_instructions = None
            for msg in reversed(messages):
                if isinstance(msg, AIMessage):
                    content = msg.content.strip() if hasattr(msg, 'content') and msg.content else ""
                    if not content:
                        continue
                    
                    # Check if the response starts with this worker's name followed by colon
                    # Format: "WorkerName: [instructions]"
                    worker_prefix = f"{worker_name}:"
                    worker_prefix_lower = worker_prefix.lower()
                    content_lower = content.lower()
                    
                    if content_lower.startswith(worker_prefix_lower):
                        # Extract instructions after the worker name
                        supervisor_instructions = content[len(worker_prefix):].strip()
                        break
                    elif worker_name.lower() in content_lower and len(content) > len(worker_name) + 20:
                        # Supervisor mentioned the worker name with additional context
                        # Try to extract the relevant part
                        supervisor_instructions = content
                        break
                    # If response is just the worker name, no specific instructions provided
                    break
            
            # Build task content - include worker's input_variables data in the message
            # Workers do NOT see other workers' outputs directly
            task_parts = []
            
            if supervisor_instructions:
                # Supervisor provided specific instructions for this worker
                task_parts.append(supervisor_instructions)
            elif original_request:
                task_parts.append(original_request)
            elif input_variables:
                # Create task from input variables - keep it generic
                # The worker's own system prompt defines what to do with the input
                var_items = list(input_variables.items())
                if len(var_items) == 1:
                    key, value = var_items[0]
                    # For task/instruction keys, use the value directly
                    if key.lower() in ['task', 'instruction', 'request']:
                        task_parts.append(str(value))
                    else:
                        # For other keys, format as "key: value" to let worker interpret
                        task_parts.append(f"{key}: {value}")
                else:
                    # Multiple variables - format all of them
                    var_str = "\n".join([f"{k}: {v}" for k, v in var_items])
                    task_parts.append(var_str)
            
            # Add worker's input_variables data to the task message
            # This ensures the worker receives the actual data, not just instructions
            if worker_input_variables:
                data_parts = []
                for var in worker_input_variables:
                    var_name = var.get("name", "")
                    var_value = var.get("input", "")
                    if var_name and var_value:
                        # Format the data clearly for the worker
                        # For JSON strings, include them as-is; for other types, format nicely
                        try:
                            # Try to parse as JSON to format it nicely
                            parsed = json.loads(var_value) if isinstance(var_value, str) else var_value
                            if isinstance(parsed, dict):
                                # Format dict nicely
                                data_parts.append(f"{var_name}:\n{json.dumps(parsed, indent=2)}")
                            elif isinstance(parsed, list):
                                # Format list nicely
                                data_parts.append(f"{var_name}:\n{json.dumps(parsed, indent=2)}")
                            else:
                                data_parts.append(f"{var_name}: {var_value}")
                        except (json.JSONDecodeError, TypeError):
                            # Not JSON, include as-is
                            data_parts.append(f"{var_name}: {var_value}")
                
                if data_parts:
                    # Add data section to task content
                    if task_parts:
                        task_parts.append("\n\nInput Data:")
                    else:
                        task_parts.append("Input Data:")
                    task_parts.append("\n".join(data_parts))
            
            # Combine all parts
            if task_parts:
                task_content = "\n".join(task_parts)
            else:
                # Fallback if still no task content
                task_content = "Please complete the assigned task."
            
            clean_task_message = HumanMessage(content=task_content)
            
            # Prepare input for worker agent
            worker_input = clean_task_message.content
            
            # Prepare input for logging
            input_data = {
                "worker_name": worker_name,
                "input_message": worker_input[:500],
                "supervisor_input_variables": state.get("input_variables", {}),
                "worker_input_variables": worker_input_variables,
                "message_count": len(messages)
            }
            
            # Execute worker agent
            try:
                # Create initial state for worker agent with ONLY the clean task message
                # Workers should NOT see supervisor's system message or routing prompts
                # The worker agent (SkeletonGraphAgent) has its own system prompt
                clean_messages = [clean_task_message]  # Only the task, worker will add its own system prompt
                
                # Create initial state for worker agent
                # NOTE: Do NOT pass input_variables - the task message already contains all needed info
                # Passing input_variables causes SkeletonGraphAgent to add them as duplicate JSON messages
                worker_initial_state = {
                    "messages": clean_messages,
                    "input_variables": {},  # Empty dict to prevent duplicate JSON messages
                    "final_response": None
                }
                
                # Run worker agent workflow (async)
                if hasattr(worker_agent, 'workflow') and worker_agent.workflow:
                    worker_result = await worker_agent.workflow.ainvoke(worker_initial_state)
                else:
                    # Fallback to execute method (synchronous)
                    # NOTE: Do NOT pass input_variables - the task message already contains all needed info
                    worker_result = worker_agent.execute(worker_input, {
                        "input_variables": [],  # Empty list to prevent duplicate JSON messages
                        "chat_history": clean_messages  # Use clean messages, not original messages
                    })
                    
                    # Convert result to state format
                    if isinstance(worker_result, dict) and "response" in worker_result:
                        worker_result = worker_result["response"]
                
                # Extract worker response
                worker_messages = worker_result.get("messages", [])
                worker_final_response = worker_result.get("final_response")
                
                # Get the last AI message from worker
                worker_ai_message = None
                for msg in reversed(worker_messages):
                    if isinstance(msg, AIMessage):
                        worker_ai_message = msg
                        break
                
                if not worker_ai_message and worker_final_response:
                    worker_ai_message = AIMessage(content=str(worker_final_response))
                elif not worker_ai_message:
                    worker_ai_message = AIMessage(content="Worker agent completed task.")
                
                # Fall back to AI message content when no structured final_response
                effective_response = worker_final_response
                if not effective_response and worker_ai_message:
                    effective_response = worker_ai_message.content
                
                # Store worker response
                agent_responses = state.get("agent_responses", {})
                agent_responses[worker_name] = {
                    "response": effective_response,
                    "messages": worker_messages
                }
                
                # Prepare output for logging
                output_data = {
                    "worker_name": worker_name,
                    "response": str(effective_response)[:500] if effective_response else "No response",
                    "ai_message": worker_ai_message.content[:500] if worker_ai_message else "No AI message",
                    "message_count": len(worker_messages),
                    "status": "completed"
                }
                
                # Log input and output
                self._log_node_input_output(worker_name, input_data, output_data, "WORKER")
                
                return {
                    "messages": messages + [worker_ai_message],
                    "input_variables": state.get("input_variables", {}),
                    "next_agent": None,  # Supervisor will decide next step
                    "final_response": effective_response if effective_response else state.get("final_response"),
                    "agent_responses": agent_responses,
                    "iteration_count": state.get("iteration_count", 0)
                }
                
            except Exception as e:
                self._log_error(f"Error in worker agent '{worker_name}': {str(e)}")
                error_message = AIMessage(content=f"Error in worker agent '{worker_name}': {str(e)}")
                
                # Log error
                error_output = {
                    "worker_name": worker_name,
                    "error": str(e),
                    "status": "failed"
                }
                self._log_node_input_output(worker_name, input_data, error_output, "WORKER_ERROR")
                
                return {
                    "messages": messages + [error_message],
                    "input_variables": state.get("input_variables", {}),
                    "next_agent": "FINISH",
                    "final_response": state.get("final_response"),
                    "agent_responses": state.get("agent_responses", {}),
                    "iteration_count": state.get("iteration_count", 0)
                }
        
        return worker_node

    def _parse_literal(self, value: str, default: Any) -> Any:
        """
        Parse a string value into a Python object.
        """
        try:
            cleaned_value = re.sub(r"<class '(\w+)'>", r"\1", str(value))
            cleaned_value = re.sub(r'"type":\s*(\w+)', lambda m: f'"type": "{m.group(1)}"', cleaned_value)
            return ast.literal_eval(cleaned_value)
        except (ValueError, SyntaxError) as e:
            logger.debug(f"Failed to parse literal value: {value}. Error: {str(e)}")
            if isinstance(value, str):
                if ',' in value:
                    return [item.strip() for item in value.split(',')]
                elif ' ' in value:
                    return value.split()
            return default

    def execute(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the supervisor system with the provided inputs (synchronous wrapper).
        Supports both single input and batch processing.

        Args:
            input (str): The primary input text, or JSON string/list for batch processing
            metadata (Dict[str, Any]): Additional metadata including:
                - chat_history: Optional chat history for context
                - input_variables: Values for input variables
                - data: List of data items for batch processing (optional)

        Returns:
            Dict[str, Any]: Dictionary containing the results and execution metadata
        """
        # Check if batch processing is requested
        if "data" in metadata and metadata["data"]:
            return self._process_batch_execution(input, metadata)
        
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                try:
                    import nest_asyncio
                    nest_asyncio.apply()
                    return loop.run_until_complete(self._execute(input, metadata))
                except ImportError:
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        future = executor.submit(asyncio.run, self._execute(input, metadata))
                        return future.result()
            else:
                return loop.run_until_complete(self._execute(input, metadata))
        except RuntimeError as e:
            # Handle case where there's no event loop (e.g., in Django thread pool)
            if "no current event loop" in str(e).lower() or "no running event loop" in str(e).lower():
                return asyncio.run(self._execute(input, metadata))
            else:
                raise

    async def _execute(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the supervisor system with the provided inputs (async implementation).

        Args:
            input (str): The primary input text
            metadata (Dict[str, Any]): Additional metadata

        Returns:
            Dict[str, Any]: Dictionary containing the results and execution metadata
        """
        # Get chat history from metadata
        chat_history = metadata.get("chat_history", [])
        
        # Convert history to BaseMessage objects
        processed_history = self._parse_history(chat_history)
        
        # Add the main input only if it's not empty
        # Empty input will be handled in the supervisor node with input variables
        messages = processed_history
        if input and input.strip():
            messages = processed_history + [HumanMessage(content=input)]
        
        # Validate and clean messages to ensure no incomplete tool call chains
        # This prevents OpenAI API errors about missing tool responses
        messages = self._validate_message_chain(messages)
        
        # Parse input variables
        input_variables = self._parse_input_variables(metadata.get("input_variables", []))
        
        try:
            with get_openai_callback() as cb:
                # Initialize state
                initial_state = {
                    "messages": messages,
                    "input_variables": input_variables,
                    "next_agent": None,
                    "final_response": None,
                    "agent_responses": {},
                    "iteration_count": 0
                }
                
                # Run the supervisor workflow
                result = await self.workflow.ainvoke(initial_state)
                
                # Derive a user-facing message.
                # - Prefer an explicit final_response (structured or direct)
                # - Otherwise fall back to the last meaningful AIMessage content
                final_response = result.get("final_response")
                final_message: Union[str, Dict[str, Any]]
                if final_response is not None and final_response != "":
                    final_message = final_response
                else:
                    # Find last AI message that isn't just a finish token
                    last_ai_content = None
                    for msg in reversed(result.get("messages", []) or []):
                        if isinstance(msg, AIMessage) and getattr(msg, "content", None):
                            content = str(msg.content).strip()
                            if content and content.lower() != "finish":
                                last_ai_content = content
                                break
                    final_message = last_ai_content or "Task completed."

                # Process result
                final_result = {
                    "success": True,
                    "message": str(final_message),
                    "response": result,
                    "agent_responses": result.get("agent_responses", {}),
                    "metainfo": self._get_callback_metadata(cb)
                }
                
                return final_result
                
        except Exception as e:
            self._log_error(f"Error executing supervisor system: {str(e)}")
            return {
                "success": False,
                "message": f"Error executing supervisor system: {str(e)}",
                "metainfo": {}
            }

    def _parse_history(self, chat_history: List):
        """
        Parses the chat history to convert it into a list of BaseMessage objects.
        """
        parsed_history = []
        for msg in chat_history:
            if isinstance(msg, BaseMessage):
                parsed_history.append(msg)
            elif isinstance(msg, tuple) and len(msg) == 2:
                role, content = msg
                if role.lower() == "user" or role.lower() == "human":
                    parsed_history.append(HumanMessage(content=content))
                elif role.lower() == "assistant" or role.lower() == "ai":
                    parsed_history.append(AIMessage(content=content))
                elif role.lower() == "system":
                    parsed_history.append(SystemMessage(content=content))
                else:
                    parsed_history.append(HumanMessage(content=f"{role}: {content}"))
            else:
                parsed_history.append(HumanMessage(content=str(msg)))
        
        return parsed_history

    def _parse_input_variables(self, input_variables: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Parses the input variables from the provided list into a dictionary.
        Merges supervisor input variables with execution-time input variables.
        Execution-time values override supervisor default values.
        """
        parsed_variables = {}
        
        # First, add supervisor input variables with their default values
        if hasattr(self, 'supervisor_input_variables') and self.supervisor_input_variables:
            for var_def in self.supervisor_input_variables:
                if isinstance(var_def, dict) and "name" in var_def:
                    name = var_def["name"]
                    default_value = var_def.get("input", "")
                    parsed_variables[name] = default_value
        
        # Then, override with execution-time input variables
        for var in input_variables:
            if isinstance(var, dict) and "name" in var:
                name = var["name"]
                value = var.get("input", "")
                parsed_variables[name] = value
            else:
                self._log_warning(f"Invalid input variable format: {var}")
        
        return parsed_variables

    def _get_callback_metadata(self, cb) -> Dict[str, Any]:
        """
        Get metadata from the OpenAI callback.
        """
        return {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": cb.total_cost
        }
    
    def _process_batch_execution(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Process batch execution for multiple inputs.
        
        Args:
            input (str): The primary input text (used as template/base input)
            metadata (Dict[str, Any]): Metadata containing 'data' list for batch processing
            
        Returns:
            Dict[str, Any]: Dictionary containing batch processing results
        """
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                try:
                    import nest_asyncio
                    nest_asyncio.apply()
                    return loop.run_until_complete(self._process_batch_data(input, metadata))
                except ImportError:
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        future = executor.submit(asyncio.run, self._process_batch_data(input, metadata))
                        return future.result()
            else:
                return loop.run_until_complete(self._process_batch_data(input, metadata))
        except RuntimeError as e:
            if "no current event loop" in str(e).lower() or "no running event loop" in str(e).lower():
                return asyncio.run(self._process_batch_data(input, metadata))
            else:
                raise
    
    async def _process_batch_data(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Process a batch of data items through the supervisor workflow.
        
        Args:
            input (str): Base input text (can be a template)
            metadata (Dict[str, Any]): Metadata containing 'data' list for batch processing
            
        Returns:
            Dict[str, Any]: Results of batch processing
        """
        with get_openai_callback() as cb:
            response = []
            
            try:
                # Get data from metadata
                data = metadata.get("data", [])
                
                # Parse data if it's a string
                if isinstance(data, str):
                    data = self._parse_literal(data, [])
                
                if not isinstance(data, list):
                    raise ValueError("Batch data must be a list")
                
                total_items = len(data)
                self._log_info(f"Processing batch of {total_items} items through supervisor workflow")
                
                # Get chat history and input variables from metadata
                chat_history = metadata.get("chat_history", [])
                processed_history = self._parse_history(chat_history)
                base_input_variables = self._parse_input_variables(metadata.get("input_variables", []))
                
                # Process each data item
                for i, data_item in enumerate(data, 1):
                    self._log_info(f"Processing item {i}/{total_items}")
                    
                    # Prepare input - if data_item is a dict, merge with input_variables
                    # Otherwise, combine base input with data_item as text
                    if isinstance(data_item, dict):
                        item_input_variables = {**base_input_variables, **data_item}
                        item_input = input  # Use base input
                    else:
                        # Combine base input with data item
                        if input and input.strip():
                            item_input = f"{input} {str(data_item)}"
                        else:
                            item_input = str(data_item)
                        item_input_variables = base_input_variables
                    
                    # Prepare messages
                    messages = processed_history + [HumanMessage(content=item_input)]
                    
                    # Validate and clean messages to ensure no incomplete tool call chains
                    messages = self._validate_message_chain(messages)
                    
                    # Initialize state
                    initial_state = {
                        "messages": messages,
                        "input_variables": item_input_variables,
                        "next_agent": None,
                        "final_response": None,
                        "agent_responses": {},
                        "iteration_count": 0
                    }
                    
                    # Run the supervisor workflow
                    result = await self.workflow.ainvoke(initial_state)
                    
                    # Process structured response
                    final_response = result.get("final_response")
                    if final_response:
                        # Convert Pydantic model to dict if needed
                        if hasattr(final_response, 'model_dump'):
                            final_response = final_response.model_dump()
                        elif hasattr(final_response, 'dict'):
                            final_response = final_response.dict()
                        elif not isinstance(final_response, dict):
                            final_response = {"output": str(final_response)}
                    
                    # Store result
                    response.append({
                        "item": i,
                        "input": item_input if isinstance(data_item, str) else data_item,
                        "final_response": final_response,
                        "agent_responses": result.get("agent_responses", {})
                    })
                
                # Create the final result with metadata
                result = {
                    "success": True,
                    "message": json.dumps(response, indent=2, default=str),
                    "response": response,
                    "metainfo": self._get_callback_metadata(cb)
                }
                
            except Exception as e:
                self._log_error(f"Error processing batch data: {str(e)}")
                result = {
                    "success": False,
                    "message": f"Error processing batch data: {str(e)}",
                    "metainfo": self._get_callback_metadata(cb)
                }
            
            return result

    def print_graph(self):
        """
        Prints the supervisor graph in the terminal.
        """
        try:
            graph = self.workflow.get_graph()
            try:
                print("\n" + "="*80)
                print("SUPERVISOR GRAPH")
                print("="*80)
                graph.print_ascii()
                print("="*80 + "\n")
            except AttributeError:
                print("\n" + "="*80)
                print("SUPERVISOR GRAPH (Mermaid)")
                print("="*80)
                try:
                    mermaid = graph.draw_mermaid()
                    print(mermaid)
                except Exception:
                    print(f"Graph nodes: {list(graph.nodes.keys()) if hasattr(graph, 'nodes') else 'N/A'}")
                print("="*80 + "\n")
        except Exception as e:
            self._log_error(f"Failed to print graph: {str(e)}")
            print(f"\nError printing graph: {str(e)}\n")