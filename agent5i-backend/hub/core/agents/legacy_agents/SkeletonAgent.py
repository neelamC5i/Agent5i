"""
Module Name: SkeletonAgent.py
Description: This module contains the SkeletonAgent class that provides a flexible agent framework
             where all configuration is dynamically loaded from user input. This includes system prompts,
             rules, input variables, LLM configuration, output structure, and tools.
Author: Agent Hub Team
Last Modified: 2025-08-05
"""

import ast
import json
import logging
import re
from typing import Any, Dict, List, Optional, Union, Callable

from colorama import Fore, Style
from langchain.agents import AgentExecutor
from langchain.agents.format_scratchpad import format_to_openai_function_messages
from langchain_community.callbacks import get_openai_callback
from langchain_core.agents import AgentActionMessageLog, AgentFinish
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.pydantic_v1 import Field, create_model
from tqdm import tqdm

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)
from hub.core.llm.base import get_llm_instance

from hub.utils.logging_handler import logging as agent_logging

# Configure module logger
logger = logging.getLogger(__name__)


class SkeletonAgent:
    """
    A flexible agent that takes all configuration from user input including:
    - System prompt
    - Rules to be applied in the system prompt
    - Input variables
    - LLM configuration
    - Output structure
    - Input fields
    - Tools to be used

    This agent serves as a foundation for creating custom agents without modifying code.
    It dynamically loads tools, creates structured output formats, and handles various input types.

    Args:
        metadata (Dict[str, Any]): Configuration dictionary containing:
            - model (Dict): LLM model configuration with name and parameters
            - temperature (float): Temperature for LLM (0-1)
            - tokens (int): Max tokens for LLM response
            - max_iterations (int): Max iterations for agent execution
            - system_prompt (str): Base system prompt for the agent
            - input_variables (List[Dict]): List of input variables with names and default values
            - outputType (List[Dict]): Structure of the expected output
            - rules (List[Dict]): Rules to be applied in the system prompt
            - tools (List[str]): List of tool names to be loaded and used by the agent
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        """
        Initialize the SkeletonAgent with the provided metadata.
        
        Args:
            metadata (Dict[str, Any]): Configuration dictionary for the agent
        """
        # Extract and set LLM configuration parameters
        self._configure_llm_parameters(metadata)
        
        # Parse system prompt and add rules
        base_prompt = metadata.get("system_prompt", "You are a helpful AI assistant.")
        self.system_prompt = self._parse_prompt(metadata, base_prompt)
        
        # Parse output structure for structured responses
        self.fields = self._parse_output(metadata, {})
        
        # Configure the LLM with the specified parameters
        self._configure_llm()
        
        # Set up memory key for chat history
        self.MEMORY_KEY = "chat_history"
        
        # Extract and store input variables
        self._configure_input_variables(metadata)
        
        # Load and configure tools
        self._load_tools(metadata)
        
        # Create the prompt template with system message, input variables, and agent scratchpad
        self._create_prompt_template()
        
        # Configure LLM with tools and structured output
        self._configure_llm_with_tools()
        
        # Set up the agent with the prompt and LLM
        self._configure_agent()
        
        # Create the agent executor
        self._create_agent_executor()
        
        logger.info(f"SkeletonAgent initialized with {len(self.tools)} tools and {len(self.fields)} output fields")

    def _configure_llm_parameters(self, metadata: Dict[str, Any]) -> None:
        """
        Extract and set LLM configuration parameters from metadata.
        
        Args:
            metadata (Dict[str, Any]): Configuration dictionary
        """
        # LLM Configuration
        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o")
        else:
            logger.warning("Model configuration is not a dictionary, using default model name 'gpt-4o'.")
            self.model_name = "gpt-4o"
        self.temperature = metadata.get("temperature", 0)
        self.max_tokens = metadata.get("tokens", 3500)
        self.max_iterations = metadata.get("max_iterations", 25)
        self.user_id = metadata.get("user_id","")

    def _parse_prompt(self, metadata: Dict[str, Any], prompt: str) -> str:
        """
        Parse the system prompt from metadata and add rules.

        Args:
            metadata (Dict[str, Any]): The metadata containing rules
            prompt (str): The base system prompt

        Returns:
            str: The formatted system prompt with rules
        """
        rules = self._parse_literal(metadata.get("rules", "[]"), [])

        # Add each rule to the prompt
        for rule in rules:
            prompt += f"\n{rule['rulename']}: {rule['ruleDescription']}"

        return prompt

    def _parse_literal(self, value: str, default: Any) -> Any:
        """
        Parse a string value into a Python object.
        Handles various string formats including lists, dictionaries, and type references.

        Args:
            value (str): The string value to parse
            default (Any): The default value to return if parsing fails

        Returns:
            Any: The parsed Python object or the default value
        """
        try:
            # Handle type references in the string
            cleaned_value = re.sub(r"<class '(\w+)'>", r"\1", str(value))
            # Handle type references without quotes
            cleaned_value = re.sub(
                r'"type":\s*(\w+)', lambda m: f'"type": "{m.group(1)}"', cleaned_value)
            return ast.literal_eval(cleaned_value)
        except (ValueError, SyntaxError) as e:
            logger.debug(f"Failed to parse literal value: {value}. Error: {str(e)}")
            # Handle comma-separated values
            if isinstance(value, str):
                if ',' in value:
                    return [item.strip() for item in value.split(',')]
                elif ' ' in value:
                    return value.split()
            return default

    def _parse_output(self, metadata: Dict[str, Any], default: Any) -> Dict[str, Any]:
        """
        Parse the outputType metadata into a dictionary of field definitions.
        This defines the structure of the agent's output.

        Args:
            metadata (Dict[str, Any]): The metadata containing output structure
            default (Any): The default value to return if parsing fails

        Returns:
            Dict[str, Any]: Dictionary of output fields with their types and descriptions
        """
        try:
            output_type = self._parse_literal(
                metadata.get("outputType", "[]"), [])
            output_fields = {}

            for field in output_type:
                output_fields[field["outputKey"]] = {
                    "type": field["outputKeyType"],
                    "description": field["outputDescription"]
                }

            return output_fields
        except (ValueError, TypeError) as e:
            logger.warning(f"Failed to parse output structure: {str(e)}")
            return default

    def _configure_llm(self) -> None:
        """
        Configure the LLM with the specified parameters.
        Updates the global LLM_CONFIG and initializes the LLM instance.
        """
        # Update the global LLM configuration
        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['max_tokens'] = self.max_tokens

        # Initialize the LLM instance
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])
        logger.info(f"LLM configured: {self.model_name}, temp={self.temperature}, max_tokens={self.max_tokens}")

    def _configure_input_variables(self, metadata: Dict[str, Any]) -> None:
        """
        Extract and store input variables from metadata.
        
        Args:
            metadata (Dict[str, Any]): Configuration dictionary
        """
        input_vars = metadata.get("input_variables", [{"name": "input", "input": ""}])
        self.input_variables = [var["name"] for var in input_vars]
        logger.debug(f"Configured input variables: {self.input_variables}")

    def _load_tools(self, metadata: Dict[str, Any]) -> None:
        """
        Load and configure tools based on metadata.
        Attempts to import and instantiate each tool specified in the metadata.
        
        Args:
            metadata (Dict[str, Any]): Configuration dictionary containing tool specifications
        """
        self.tools = []
        tools_str = str(metadata.get("tools", "[]"))
        tools_config = self._parse_literal(tools_str, []) if isinstance(tools_str, str) else []
        
        # Handle both tool names and tool instances
        for tool_name in tools_config:
            if not tool_name:
                continue
                
            try:
                # Try to import from specified module path
                module_path = f"hub.core.agenttools.{tool_name}"
                module = __import__(module_path, fromlist=[tool_name])
                tool_class = getattr(module, tool_name)
                tool_instance = tool_class()
                self.tools.append(tool_instance)
                logger.info(f"Successfully loaded tool: {tool_name}")
            except (ImportError, AttributeError) as e:
                logger.error(f"Failed to load tool {tool_name}: {str(e)}")

    def _create_prompt_template(self) -> None:
        """
        Create the prompt template with system message, input variables, and agent scratchpad.
        """
        messages = [
            ("system", self.system_prompt),
            MessagesPlaceholder(variable_name=self.MEMORY_KEY),
        ]

        # Add human message for input if not already in input_variables
        if "input" not in self.input_variables:
            messages.append(("human", "input: {input}"))

        # Add human messages for each input variable
        for var in self.input_variables:
            messages.append(("human", f"{var}: {{{var}}}"))
            
        # Add placeholder for agent scratchpad (intermediate reasoning)
        messages.append(MessagesPlaceholder(variable_name="agent_scratchpad"))

        self.prompt = ChatPromptTemplate.from_messages(messages)
        logger.debug("Created prompt template with system message and input variables")

    def _configure_llm_with_tools(self) -> None:
        """
        Configure LLM with tools and structured output.
        Creates a Pydantic model for structured output if fields are provided.
        """
        self.functions = []
        
        # Add tools to the functions
        for tool in self.tools:
            self.functions.append(tool)
        
        # Create Pydantic model for structured output if fields are provided
        if self.fields:
            self.MetadataModel = self._create_pydantic_model()
            if self.MetadataModel:
                self.functions.append(self.MetadataModel)
        
        # Bind functions to the LLM if any are available
        if self.functions:
            self.llm_with_tools = self.llm.bind_functions(self.functions)
            logger.info(f"LLM configured with {len(self.functions)} functions")
        else:
            self.llm_with_tools = self.llm
            logger.info("LLM configured without functions")

    def _create_pydantic_model(self) -> Optional[Any]:
        """
        Dynamically create a Pydantic class based on user-provided fields.
        This model defines the structure of the agent's output.

        Returns:
            Optional[Any]: A Pydantic model class or None if no fields are provided
        """
        if not self.fields:
            return None
            
        try:
            field_definitions = {
                field_name: (field_info['type'], Field(
                    description=field_info['description']))
                for field_name, field_info in self.fields.items()
            }

            model = create_model('OutputFormat', **field_definitions)
            logger.debug(f"Created Pydantic model with fields: {list(self.fields.keys())}")
            return model
        except Exception as e:
            logger.error(f"Failed to create Pydantic model: {str(e)}")
            return None

    def _configure_agent(self) -> None:
        """
        Configure the agent with the prompt, LLM, and input variables.
        """
        # Create a dictionary of input variables and their mapping functions
        input_mapping = {
            "chat_history": lambda x: x["chat_history"],
            "input": lambda x: x["input"],
            "agent_scratchpad": lambda x: format_to_openai_function_messages(
                x["intermediate_steps"]
            ),
        }
        
        # Add mapping for each input variable
        for var in self.input_variables:
            if var != "input":
                input_mapping[var] = lambda x, v=var: x.get(v, "")
        
        # Configure the agent with the input mapping, prompt, LLM, and parser
        self.agent = (
            input_mapping
            | self.prompt
            | self.llm_with_tools
            | self.parse
        )
        
        logger.debug("Agent configured with prompt, LLM, and input variables")

    def _create_agent_executor(self) -> None:
        """
        Create the agent executor with the configured agent and tools.
        """
        self.agent_executor = AgentExecutor(
            agent=self.agent,
            tools=self.tools,
            max_iterations=self.max_iterations,
            verbose=True,
            stream_runnable=False,
            return_intermediate_steps=True,
            handle_parsing_errors=True
        )
        
        logger.info(f"Agent executor created with max_iterations={self.max_iterations}")

    def parse(self, output) -> Union[AgentFinish, AgentActionMessageLog]:
        """
        Parse the output from the agent and handle function calls.
        Determines whether to return a final result or execute a tool.

        Args:
            output: The output from the agent

        Returns:
            Union[AgentFinish, AgentActionMessageLog]: Either a final result or a tool action
        """
        # Print the final output before invoking the LLM
        print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 100}")
        print(Fore.MAGENTA + f"AGENT OUTPUT:")
        print(Fore.GREEN + f"{output}")
        print(Style.BRIGHT + Fore.CYAN + f"{'=' * 100}\n")

        # If no function was invoked, return the content as the final result
        if "function_call" not in output.additional_kwargs:
            return AgentFinish(return_values={"output": output.content}, log=output.content)

        # Parse out the function call
        function_call = output.additional_kwargs["function_call"]
        name = function_call["name"]
        
        # Parse the function arguments
        try:
            inputs = json.loads(function_call["arguments"])
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse function arguments: {str(e)}")
            inputs = {}
        
        # If the OutputFormat function was invoked, return the structured output
        if name == "OutputFormat":
            return AgentFinish(return_values=inputs, log=str(function_call))
        # Otherwise, return an agent action to execute the tool
        else:
            return AgentActionMessageLog(
                tool=name, tool_input=inputs, log="", message_log=[output]
            )

    def execute(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the agent with the provided inputs.
        Handles both single inputs and batch processing of data.

        Args:
            input (str): The primary input text
            metadata (Dict[str, Any]): Additional metadata including:
                - chat_history: Optional chat history for context
                - input_variables: Values for the input variables defined during initialization

        Returns:
            Dict[str, Any]: Dictionary containing the results and execution metadata
        """
        # Get chat history from metadata
        history = metadata.get("chat_history", [])

        # Extract input values from input_variables in metadata
        input_vars = metadata.get("input_variables", [])

        # Prepare execution inputs
        execution_inputs = {"input": input, "chat_history": history}
        
        # Add values for each input variable
        for var_dict in input_vars:
            if var_dict["name"] in self.input_variables:
                execution_inputs[var_dict["name"]] = var_dict.get("input", "")
        
        # Check if we're processing batch data
        if "data" in execution_inputs:
            return self._process_batch_data(execution_inputs)
        else:
            return self._process_single_input(execution_inputs)

    def _process_batch_data(self, execution_inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a batch of data items.
        
        Args:
            execution_inputs (Dict[str, Any]): The execution inputs including data array
            
        Returns:
            Dict[str, Any]: Results of batch processing
        """
        with get_openai_callback() as cb:
            response = []
            
            try:
                # Create a copy of inputs without the data field
                data_inputs = execution_inputs.copy()
                data = data_inputs.pop("data")
                
                # Parse data if it's a string
                if isinstance(data, str):
                    data = self._parse_literal(data, [])
                
                total_docs = len(data)
                logger.info(f"Processing batch of {total_docs} documents")

                # Process each data item with a progress bar
                with tqdm(total=total_docs, desc="Processing documents") as pbar:
                    for doc in data:
                        # Add the current data item to the inputs
                        data_inputs["data"] = doc
                        
                        # Print the prompt for debugging
                        self._print_formatted_prompt(data_inputs)
                        
                        # Invoke the agent
                        result = self.agent_executor.invoke(data_inputs, return_only_outputs=True)
                        
                        # Process the result based on whether fields were provided
                        processed_result = self._process_result(result)
                        response.append(processed_result)
                        pbar.update(1)
                
                # Create the final result with metadata
                result = {
                    "success": True,
                    "message": json.dumps(response),
                    "metainfo": self._get_callback_metadata(cb)
                }
                
            except Exception as e:
                logger.error(f"Error processing batch data: {str(e)}")
                result = {
                    "success": False,
                    "message": f"Error processing batch data: {str(e)}",
                    "metainfo": self._get_callback_metadata(cb)
                }
                
            return result

    def _process_single_input(self, execution_inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a single input.
        
        Args:
            execution_inputs (Dict[str, Any]): The execution inputs
            
        Returns:
            Dict[str, Any]: Result of processing
        """
        with get_openai_callback() as cb:
            try:
                # Print the prompt for debugging
                self._print_formatted_prompt(execution_inputs)
                
                # Invoke the agent
                response = self.agent_executor.invoke(execution_inputs, return_only_outputs=True)
                
                # Process the result based on whether fields were provided
                dict_data = self._process_result(response)
                
                # Create the final result with metadata
                result = {
                    "success": True,
                    "message": str(dict_data),
                    "response": response,
                    "metainfo": self._get_callback_metadata(cb)
                }
                
            except Exception as e:
                logger.error(f"Error processing input: {str(e)}")
                result = {
                    "success": False,
                    "message": f"Error processing input: {str(e)}",
                    "metainfo": self._get_callback_metadata(cb)
                }
                
            return result

    def _print_formatted_prompt(self, inputs: Dict[str, Any]) -> None:
        """
        Print the formatted prompt for debugging.
        
        Args:
            inputs (Dict[str, Any]): The inputs to format the prompt with
        """
        try:
            # Format the prompt with the inputs
            formatted_prompt = self.prompt.format_prompt(**{
                "chat_history": inputs.get("chat_history", []),
                "input": inputs.get("input", ""),
                "agent_scratchpad": format_to_openai_function_messages([]),
                **{var: inputs.get(var, "") for var in self.input_variables if var != "input"}
            })
            
            # Print the formatted prompt
            print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 100}")
            print(Fore.MAGENTA + f"PROMPT STARTS HERE")
            for msg in formatted_prompt.messages:
                print(Fore.GREEN + f"{msg.content}")
            print(Fore.MAGENTA + f"PROMPT ENDS HERE")
            print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 100}")
        except Exception as e:
            logger.error(f"Error printing formatted prompt: {str(e)}")

    def _process_result(self, result: Dict[str, Any]) -> Union[Dict[str, Any], str]:
        """
        Process the result from the agent executor.
        
        Args:
            result (Dict[str, Any]): The result from the agent executor
            
        Returns:
            Union[Dict[str, Any], str]: Processed result
        """
        try:
            # Handle response based on whether fields were provided
            if self.fields:
                output = result.get("output", result)
                
                # Handle string output that might be a literal
                if isinstance(output, str):
                    try:
                        output = ast.literal_eval(output)
                    except (ValueError, SyntaxError):
                        pass
                
                # Handle non-dictionary responses
                if not isinstance(output, dict):
                    return {"response": str(output)}
                else:
                    # Safely extract available fields, use None for missing fields
                    return {key: output.get(key) for key in self.fields.keys()}
            else:
                # Return the output as a string if no fields are defined
                return str(result.get("output", result))
        except Exception as e:
            logger.error(f"Error processing result: {str(e)}")
            return str(result)

    def _get_callback_metadata(self, cb) -> Dict[str, Any]:
        """
        Get metadata from the OpenAI callback.
        
        Args:
            cb: The OpenAI callback object
            
        Returns:
            Dict[str, Any]: Metadata about the API call
        """
        return {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": cb.total_cost
        }
