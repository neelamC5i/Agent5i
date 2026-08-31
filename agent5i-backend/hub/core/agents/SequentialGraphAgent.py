"""
Module Name: SequentialGraphAgent
Description: This module contains a sequential multi-agent system built with LangGraph that provides
             a flexible framework for creating sequential agent chains where agents are connected
             in sequence (Node1 -> Node2 -> Node3 -> ... -> NodeN). All configuration is dynamically 
             loaded from user input.
Author: Abhishek Singh
Last Modified: 2025-12-24
"""

from colorama import Fore, Style
import asyncio, logging, re, ast, json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict, Annotated, Sequence

from hub.core.agents.SkeletonGraphAgent import SkeletonGraphAgent

from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, END
from langchain_community.callbacks import get_openai_callback
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, BaseMessage

# Configure logging
logger = logging.getLogger(__name__)

class SequentialState(TypedDict):
    """
    Represents the state of the sequential multi-agent system.
    """
    messages: Annotated[Sequence[BaseMessage], add_messages]  # List of messages exchanged
    input_variables: Dict[str, Any]  # Input variables provided to the system
    node_responses: Dict[str, Any]  # Store responses from each node (for logging/debugging)
    final_response: Optional[Dict[str, Any]]  # Final structured response

class SequentialGraphAgent:
    """
    A flexible sequential multi-agent system built with LangGraph that takes all configuration from user input.
    
    Agents are connected in sequence: Node1 -> Node2 -> Node3 -> ... -> NodeN -> END
    
    Each node can be configured independently with:
    - System prompt
    - Rules
    - Input variables
    - LLM configuration
    - Output structure
    - Tools
    
    Args:
        metadata (Dict[str, Any]): Configuration dictionary containing:
            - nodes (List[Dict]): List of node agent configurations, each with:
                - name (str): Unique name/identifier for the node agent
                - system_prompt (str): System prompt for the node
                - rules (List[Dict]): Rules for the node
                - model (Dict): LLM model configuration
                - temperature (float): Temperature for LLM
                - tokens (int): Max tokens
                - tools (List[str]): List of tool names
                - use_mcp_tools (bool): Whether to enable MCP tools for this node (optional)
                - mcp_tools (List[str]): Optional list of MCP tool names to include for this node.
                  If specified, only these MCP tools will be loaded. If not specified,
                  all available MCP tools will be loaded when use_mcp_tools is True.
                - outputType (List[Dict]): Output structure (optional)
                - input_variables (List[Dict]): Input variables (optional)
            - user_id: User ID for LLM configuration
            - logging_config (Dict): Logging configuration:
                - enable_file_logging (bool): Enable saving logs to file (default: False)
                - log_file_path (str): Path to log file (default: logs/sequential_agent_YYYYMMDD_HHMMSS.log)
                - log_level (str): Logging level (default: INFO)
    """

    def __init__(self, metadata: Dict[str, Any]):
        """
        Initializes the SequentialGraphAgent with the provided metadata.
        
        Note: For MCP tools support, use the async factory method `create()` instead.

        Args:
            metadata (Dict[str, Any]): Configuration dictionary for the sequential system.
        """
        # Extract node configurations
        self.nodes_config = metadata.get("nodes", [])
        self.user_id = metadata.get("user_id", "")
        self.use_mcp_tools = metadata.get("use_mcp_tools", False)
        
        if not self.nodes_config:
            raise ValueError("At least one node agent must be configured in 'nodes'")
        
        if len(self.nodes_config) < 2:
            raise ValueError("SequentialGraphAgent requires at least 2 nodes for sequential processing")
        
        # Configure logging
        self._configure_logging(metadata.get("logging_config", {}))
        
        # Initialize node agents containers
        self.node_agents = {}
        self.node_names = []
        
        # If not using MCP tools, create agents synchronously
        if not self.use_mcp_tools:
            self._create_node_agents_sync()
            self._build_sequential_graph()
            self._log_info(f"SequentialGraphAgent initialized with {len(self.node_agents)} nodes")
            self._log_info(f"Node sequence: {' -> '.join(self.node_names)}")

    @classmethod
    async def create(cls, metadata: Dict[str, Any]):
        """
        Async factory method to create and configure a SequentialGraphAgent instance.
        This is required when MCP tools are used by any node agent.

        Args:
            metadata (Dict[str, Any]): Configuration dictionary.

        Returns:
            SequentialGraphAgent: Configured instance.
        """
        # Force use_mcp_tools to True when using create()
        metadata["use_mcp_tools"] = True
        
        self = cls(metadata)
        
        # Create node agents asynchronously
        await self._create_node_agents_async()
        
        # Build the sequential graph
        self._build_sequential_graph()
        
        self._log_info(f"SequentialGraphAgent initialized with {len(self.node_agents)} nodes (async)")
        self._log_info(f"Node sequence: {' -> '.join(self.node_names)}")
        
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
                self.log_file_path = log_dir / f"sequential_agent_{timestamp}.log"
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

    def _log_node_input_output(self, node_name: str, input_data: Any, output_data: Any, node_type: str = "NODE"):
        """
        Logs structured input and output for a node.
        
        Args:
            node_name (str): Name of the node
            input_data (Any): Input data to the node
            output_data (Any): Output data from the node
            node_type (str): Type of node (NODE, etc.)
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

    def _create_node_agents_sync(self):
        """
        Creates node agent instances from the configuration (synchronous version).
        Use this when MCP tools are not needed.
        """
        for node_config in self.nodes_config:
            try:
                node_name = node_config.get("name")
                if not node_name:
                    self._log_warning("Node agent missing 'name', skipping...")
                    continue
                
                # Check for duplicate names
                if node_name in self.node_agents:
                    self._log_warning(f"Duplicate node name '{node_name}' found. Appending index.")
                    node_name = f"{node_name}_{len(self.node_agents)}"
                
                # Prepare metadata for SkeletonGraphAgent
                node_metadata = {
                    "model": node_config.get("model", {"input": "gpt-4o"}),
                    "temperature": node_config.get("temperature", 0),
                    "tokens": node_config.get("tokens", 3500),
                    "system_prompt": node_config.get("system_prompt", f"You are a {node_name} agent."),
                    "rules": node_config.get("rules", []),
                    "tools": node_config.get("tools", []),
                    "outputType": node_config.get("outputType", []),
                    "input_variables": node_config.get("input_variables", []),
                    "user_id": self.user_id,
                    "use_mcp_tools": False
                }
                
                # Create node agent instance (synchronous)
                node_agent = SkeletonGraphAgent(node_metadata)
                self.node_agents[node_name] = node_agent
                self.node_names.append(node_name)
                
                self._log_info(f"Created node agent: {node_name}")
                
            except Exception as e:
                self._log_error(f"Failed to create node agent {node_config.get('name', 'unknown')}: {str(e)}")
                continue

    async def _create_node_agents_async(self):
        """
        Creates node agent instances from the configuration (asynchronous version).
        Use this when MCP tools are needed.
        """
        for node_config in self.nodes_config:
            try:
                node_name = node_config.get("name")
                if not node_name:
                    self._log_warning("Node agent missing 'name', skipping...")
                    continue
                
                # Check for duplicate names
                if node_name in self.node_agents:
                    self._log_warning(f"Duplicate node name '{node_name}' found. Appending index.")
                    node_name = f"{node_name}_{len(self.node_agents)}"
                
                # Prepare metadata for SkeletonGraphAgent
                node_metadata = {
                    "model": node_config.get("model", {"input": "gpt-4o"}),
                    "temperature": node_config.get("temperature", 0),
                    "tokens": node_config.get("tokens", 3500),
                    "system_prompt": node_config.get("system_prompt", f"You are a {node_name} agent."),
                    "rules": node_config.get("rules", []),
                    "tools": node_config.get("tools", []),
                    "outputType": node_config.get("outputType", []),
                    "input_variables": node_config.get("input_variables", []),
                    "user_id": self.user_id,
                    "use_mcp_tools": node_config.get("use_mcp_tools", True),  # Default to True for async creation
                    "mcp_tools": node_config.get("mcp_tools", [])  # Optional: list of MCP tool names to include
                }
                
                # Create node agent instance (asynchronous - supports MCP tools)
                node_agent = await SkeletonGraphAgent.create(node_metadata)
                self.node_agents[node_name] = node_agent
                self.node_names.append(node_name)
                
                self._log_info(f"Created node agent (async): {node_name}")
                
            except Exception as e:
                self._log_error(f"Failed to create node agent {node_config.get('name', 'unknown')}: {str(e)}")
                continue

    def _build_sequential_graph(self):
        """
        Builds the sequential graph using LangGraph.
        Connects nodes in sequence: Node1 -> Node2 -> Node3 -> ... -> NodeN -> END
        """
        try:
            # Initialize the state graph
            self.graph = StateGraph(SequentialState)
            
            # Add node agent nodes
            for node_name in self.node_names:
                self.graph.add_node(node_name, self._create_node_function(node_name))
            
            # Set entry point to first node
            self.graph.set_entry_point(self.node_names[0])
            
            # Connect nodes sequentially
            for i in range(len(self.node_names)):
                current_node = self.node_names[i]
                
                if i < len(self.node_names) - 1:
                    # Connect to next node
                    next_node = self.node_names[i + 1]
                    self.graph.add_edge(current_node, next_node)
                else:
                    # Last node connects to END
                    self.graph.add_edge(current_node, END)
            
            # Compile the graph
            self.workflow = self.graph.compile()
            
            self._log_info("Sequential graph built successfully")
            
        except Exception as e:
            self._log_error(f"Failed to build sequential graph: {str(e)}")
            raise

    def _create_node_function(self, node_name: str):
        """
        Creates a node function for the given node agent.
        
        In a sequential flow:
        - First node receives the original user input and input_variables
        - Subsequent nodes receive the OUTPUT from the previous node as their input
        
        Args:
            node_name (str): Name of the node
            
        Returns:
            Callable: Node function that executes the node agent
        """
        async def node_function(state: SequentialState) -> SequentialState:
            """
            Node function that executes the node agent (async).
            """
            node_agent = self.node_agents[node_name]
            node_index = self.node_names.index(node_name)
            
            # Get input variables from state
            input_variables = state.get("input_variables", {})
            
            # Get previous node responses from state
            node_responses = state.get("node_responses", {})
            
            # Build the task message for this node
            # Similar to SupervisorGraphAgent's worker node pattern
            task_content = None
            
            if node_index == 0:
                # FIRST NODE: Create task from input variables
                # The node's own system prompt defines what to do with the input
                if input_variables:
                    var_items = list(input_variables.items())
                    if len(var_items) == 1:
                        key, value = var_items[0]
                        # For task/instruction keys, use the value directly
                        if key.lower() in ['task', 'instruction', 'request', 'input']:
                            task_content = str(value)
                        else:
                            # For other keys, format as "key: value" to let node interpret
                            task_content = f"{key}: {value}"
                    else:
                        # Multiple variables - format all of them
                        task_content = "\n".join([f"{k}: {v}" for k, v in var_items])
                else:
                    # Check for original user message
                    original_messages = state.get('messages', [])
                    for msg in original_messages:
                        if isinstance(msg, HumanMessage):
                            content = msg.content.strip() if hasattr(msg, 'content') and msg.content else ""
                            if content:
                                task_content = content
                                break
                
                # Fallback if still no task content
                if not task_content:
                    task_content = "Please complete the assigned task."
                
                # NOTE: Do NOT pass input_variables - the task message already contains all needed info
                # Passing input_variables causes SkeletonGraphAgent to add them as duplicate JSON messages
                node_input_variables = {}
                
            else:
                # SUBSEQUENT NODES: Include the original input AND ALL previous node outputs
                # This ensures all nodes have full context of the entire pipeline
                
                # Build task with original input + all previous node outputs
                task_parts = []
                
                # First, include the original input so all nodes have context
                if input_variables:
                    task_parts.append("=== ORIGINAL INPUT ===")
                    for k, v in input_variables.items():
                        task_parts.append(f"{k}: {v}")
                    task_parts.append("=== END OF ORIGINAL INPUT ===\n")
                
                # Then, include ALL previous nodes' outputs in sequence
                # This allows later nodes to see the full pipeline context
                for prev_node_idx in range(node_index):
                    prev_node_name = self.node_names[prev_node_idx]
                    prev_node_response = node_responses.get(prev_node_name, {})
                    prev_output = prev_node_response.get("response")
                    
                    if prev_output:
                        task_parts.append(f"=== OUTPUT FROM {prev_node_name.upper()} ===")
                        
                        if isinstance(prev_output, dict):
                            # Format dict response nicely
                            for key, value in prev_output.items():
                                task_parts.append(f"{key}: {value}")
                        else:
                            # Include full response
                            task_parts.append(str(prev_output))
                        
                        task_parts.append(f"=== END OF {prev_node_name.upper()} OUTPUT ===\n")
                
                # Add instruction
                task_parts.append(f"Please process the above information according to your role as {node_name}.")
                
                task_content = "\n".join(task_parts) if task_parts else "No input available. Please complete the assigned task."
                
                # NOTE: Do NOT pass input_variables - the task message already contains all needed info
                # Passing input_variables causes SkeletonGraphAgent to add them as duplicate JSON messages
                node_input_variables = {}
            
            # Create clean task message
            clean_task_message = HumanMessage(content=task_content)
            
            # Prepare input for node agent - only the task, node will add its own system prompt
            clean_messages = [clean_task_message]
            
            # Prepare input for logging (full, no truncation)
            input_data = {
                "node_name": node_name,
                "node_index": node_index,
                "input_message": task_content if isinstance(task_content, str) else str(task_content),
                "input_variables": node_input_variables,
                "message_count": len(clean_messages)
            }
            
            # Execute node agent
            try:
                # Create initial state for node agent with ONLY the clean task message
                # Nodes should NOT see previous node's system messages
                # The node agent (SkeletonGraphAgent) has its own system prompt
                node_initial_state = {
                    "messages": clean_messages,
                    "input_variables": node_input_variables,
                    "final_response": None
                }
                
                # Run node agent workflow (async)
                if hasattr(node_agent, 'workflow') and node_agent.workflow:
                    node_result = await node_agent.workflow.ainvoke(node_initial_state)
                else:
                    # Fallback to execute method (synchronous)
                    # NOTE: Do NOT pass input_variables - the task message already contains all needed info
                    node_result = node_agent.execute(task_content, {
                        "input_variables": [],  # Empty list to prevent duplicate JSON messages
                        "chat_history": clean_messages  # Use clean messages, not original messages
                    })
                    
                    # Convert result to state format
                    if isinstance(node_result, dict) and "response" in node_result:
                        node_result = node_result["response"]
                
                # Extract node response
                result_messages = node_result.get("messages", [])
                node_final_response = node_result.get("final_response")
                
                # Convert structured response (Pydantic model) to dict for proper storage
                if node_final_response:
                    if hasattr(node_final_response, 'model_dump'):
                        node_final_response_dict = node_final_response.model_dump()
                    elif hasattr(node_final_response, 'dict'):
                        node_final_response_dict = node_final_response.dict()
                    elif isinstance(node_final_response, dict):
                        node_final_response_dict = node_final_response
                    else:
                        node_final_response_dict = {"output": str(node_final_response)}
                else:
                    node_final_response_dict = None
                
                # Get the last AI message from node (needed for forwarding to next node when final_response is None)
                node_ai_message = None
                for msg in reversed(result_messages):
                    if isinstance(msg, AIMessage):
                        node_ai_message = msg
                        break
                
                # Response to pass to the next node: prefer structured final_response; when the node
                # has no outputType, SkeletonGraphAgent leaves final_response=None — use the last
                # AIMessage content so the next node receives the previous node's actual output.
                response_to_store = node_final_response_dict
                if response_to_store is None and node_ai_message is not None:
                    c = getattr(node_ai_message, "content", None)
                    if c is not None and isinstance(c, str):
                        response_to_store = c
                    elif c is not None:
                        response_to_store = str(c)
                
                # Store node response for logging/debugging and for building the next node's input
                updated_node_responses = node_responses.copy()
                updated_node_responses[node_name] = {
                    "response": response_to_store,
                    "messages": result_messages
                }
                
                if not node_ai_message and node_final_response_dict:
                    # Create AI message from structured response
                    output_content = json.dumps(node_final_response_dict, indent=2, default=str)
                    node_ai_message = AIMessage(content=output_content)
                elif not node_ai_message:
                    node_ai_message = AIMessage(content="Node agent completed task.")
                
                # Prepare output for logging (full, no truncation)
                output_data = {
                    "node_name": node_name,
                    "node_index": node_index,
                    "response": str(node_final_response_dict) if node_final_response_dict else "No structured response",
                    "ai_message": node_ai_message.content if node_ai_message else "No AI message",
                    "message_count": len(result_messages),
                    "status": "completed"
                }
                
                # Log input and output
                self._log_node_input_output(node_name, input_data, output_data, "NODE")
                
                # final_response for the workflow: use structured output, or when the node has no
                # outputType, use the AI output (response_to_store) so the overall result is not
                # "Task completed." — store as {"output": str} for _execute to unwrap.
                final_response_value = node_final_response_dict
                if final_response_value is None and response_to_store is not None:
                    final_response_value = {"output": response_to_store}
                if final_response_value is None:
                    final_response_value = state.get("final_response")
                # Return updated state
                return {
                    "messages": [node_ai_message],  # LangGraph will append this to existing messages
                    "input_variables": input_variables,  # Preserve original input_variables for reference
                    "node_responses": updated_node_responses,
                    "final_response": final_response_value
                }
                
            except Exception as e:
                self._log_error(f"Error in node agent '{node_name}': {str(e)}")
                error_message = AIMessage(content=f"Error in node agent '{node_name}': {str(e)}")
                
                # Log error
                error_output = {
                    "node_name": node_name,
                    "node_index": node_index,
                    "error": str(e),
                    "status": "failed"
                }
                self._log_node_input_output(node_name, input_data, error_output, "NODE_ERROR")
                
                return {
                    "messages": [error_message],  # LangGraph will merge this
                    "input_variables": input_variables,
                    "node_responses": node_responses,
                    "final_response": state.get("final_response")
                }
        
        return node_function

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
        Execute the sequential system with the provided inputs (synchronous wrapper).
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
        Execute the sequential system with the provided inputs (async implementation).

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
        
        # Build initial messages - only add non-empty input
        messages = processed_history.copy()
        if input and input.strip():
            messages.append(HumanMessage(content=input))
        
        # Parse input variables
        input_variables = self._parse_input_variables(metadata.get("input_variables", []))
        
        try:
            with get_openai_callback() as cb:
                # Initialize state
                initial_state = {
                    "messages": messages,
                    "input_variables": input_variables,
                    "node_responses": {},
                    "final_response": None
                }
                
                # Run the sequential workflow
                result = await self.workflow.ainvoke(initial_state)
                
                # Process structured response - convert Pydantic models to dicts
                final_response = result.get("final_response")
                if final_response:
                    # Convert Pydantic model to dict if needed
                    if hasattr(final_response, 'model_dump'):
                        final_response = final_response.model_dump()
                    elif hasattr(final_response, 'dict'):
                        final_response = final_response.dict()
                    elif not isinstance(final_response, dict):
                        final_response = {"output": str(final_response)}
                
                # Build message: use last node's AI output when stored as {"output": "..."};
                # for other dicts use json; otherwise str. Fallback to "Task completed." when empty.
                if not final_response:
                    message = "Task completed."
                elif isinstance(final_response, dict) and set(final_response.keys()) == {"output"}:
                    message = str(final_response["output"])
                elif isinstance(final_response, dict):
                    message = json.dumps(final_response, indent=2, default=str)
                else:
                    message = str(final_response)
                final_result = {
                    "success": True,
                    "message": message,
                    "response": result,
                    "node_responses": result.get("node_responses", {}),
                    "metainfo": self._get_callback_metadata(cb)
                }
                
                return final_result
                
        except Exception as e:
            self._log_error(f"Error executing sequential system: {str(e)}")
            return {
                "success": False,
                "message": f"Error executing sequential system: {str(e)}",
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
        """
        parsed_variables = {}
        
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
        Process a batch of data items through the sequential workflow.
        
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
                self._log_info(f"Processing batch of {total_items} items through sequential workflow")
                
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
                        item_input = input if input and input.strip() else ""
                    else:
                        # Combine base input with data item
                        if input and input.strip():
                            item_input = f"{input} {str(data_item)}"
                        else:
                            item_input = str(data_item)
                        item_input_variables = base_input_variables
                    
                    # Prepare messages - only add non-empty input
                    messages = processed_history.copy()
                    if item_input and item_input.strip():
                        messages.append(HumanMessage(content=item_input))
                    
                    # Initialize state
                    initial_state = {
                        "messages": messages,
                        "input_variables": item_input_variables,
                        "node_responses": {},
                        "final_response": None
                    }
                    
                    # Run the sequential workflow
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
                        "node_responses": result.get("node_responses", {})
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
        Prints the sequential graph in the terminal.
        """
        try:
            graph = self.workflow.get_graph()
            try:
                print("\n" + "="*80)
                print("SEQUENTIAL GRAPH")
                print("="*80)
                graph.print_ascii()
                print("="*80 + "\n")
            except AttributeError:
                print("\n" + "="*80)
                print("SEQUENTIAL GRAPH (Mermaid)")
                print("="*80)
                try:
                    mermaid = graph.draw_mermaid()
                    print(mermaid)
                except Exception:
                    print(f"Graph nodes: {list(graph.nodes.keys()) if hasattr(graph, 'nodes') else 'N/A'}")
                    print(f"Node sequence: {' -> '.join(self.node_names)}")
                print("="*80 + "\n")
        except Exception as e:
            self._log_error(f"Failed to print graph: {str(e)}")
            print(f"\nError printing graph: {str(e)}\n")

