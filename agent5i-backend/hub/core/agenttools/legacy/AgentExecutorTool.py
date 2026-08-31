"""
Agent Executor Tool for enabling agents to call the SkeletonAgent.
This tool allows for hierarchical agent architectures where one agent can delegate tasks to the SkeletonAgent
which adapts based on the provided metadata configuration.
"""

from typing import Dict, Any, List
from langchain_core.tools import BaseTool
from colorama import Fore, Style
from hub.core.agents.SkeletonAgent import SkeletonAgent
import logging
from datetime import datetime

# Configure module logger
logger = logging.getLogger(__name__)

class AgentExecutorTool(BaseTool):
    """
    Tool that executes the SkeletonAgent with the provided configuration.
    """

    name: str = "agent_executor"
    description: str = (
        "Tool for executing the SkeletonAgent with the provided configuration. "
        "Useful when you need to delegate a specific task to a specialized agent. "
        "Input should include: "
        "- input (str): The input text/query to send to the agent. Along with the output from previous agents. "
        "- metadata (Dict): Dictionary containing agent configuration including: "
        "  * system_prompt (str): The system prompt for the agent "
        "  * tools (List[str]): List of tool names the agent should use "
        "  * model (Dict): LLM model configuration with structure: "
        "    - name (str): Field name ('model') "
        "    - input (str): Model name (e.g., 'gpt-4o-mini') "
        "    - title (str): Display title "
        "    - values (List[str]): Available model options "
        "    - field_type (str): UI field type (e.g., 'dropdown') "
        "  * temperature (float): Temperature setting for the LLM (0.0-1.0) "
        "  * tokens (int): Max tokens for LLM response "
        "  * max_iterations (int, optional): Max iterations for agent execution. Set to atleast 5. "
        "  * rules (List[Dict], optional): List of rules with structure: "
        "    - rulename (str): Name of the rule "
        "    - ruleDescription (str): Description of the rule "
        "  * outputType (List[Dict], optional): Structure of the expected output with: "
        "    - outputKey (str): Name of the output field "
        "    - outputKeyType (str): Data type of the output field ('str', 'list', etc.) "
        "    - outputDescription (str): Description of the output field "    )
    
    def _run(
        self,
        input: str,
        metadata: Dict[str, Any] = {}
    ) -> str:
        """
        Execute the SkeletonAgent with the given input and metadata configuration.
        
        Args:
            input: Input text/query for the agent
            metadata: Dictionary containing agent configuration parameters
            
        Returns:
            The output message from the executed agent
        """
        try:
            # Log and print execution information
            logger.info(f"Executing SkeletonAgent with input: {input[:100]}...")
            logger.info(f"Agent configuration: {str(metadata)[:200]}...")
            
            print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 50}")
            print(Fore.MAGENTA + f"EXECUTING SKELETON AGENT")
            print(Fore.GREEN + f"INPUT: {input}")
            print(Style.BRIGHT + Fore.CYAN + f"{'=' * 50}\n")
            
            # Add current date to the system prompt
            if "system_prompt" in metadata:
                current_date = datetime.now().strftime("%d %B %Y")
                metadata["system_prompt"] = metadata["system_prompt"].rstrip() + f"\n\nThe current date is {current_date}."
                logger.info(f"Added current date to system prompt: {current_date}")
            
            # Instantiate the SkeletonAgent with the provided metadata
            logger.info("Instantiating SkeletonAgent with provided metadata")
            agent = SkeletonAgent(metadata)
            
            # Prepare execution metadata
            execution_metadata = {}
            if "chat_history" in metadata:
                execution_metadata["chat_history"] = metadata["chat_history"]
                logger.info(f"Using provided chat history with {len(metadata['chat_history'])} messages")
            else:
                execution_metadata["chat_history"] = []
                logger.info("No chat history provided, using empty list")
                
            # Execute the agent
            logger.info(f"Executing agent with input: {input[:100]}...")
            result = agent.execute(input, execution_metadata)
            logger.info("Agent execution completed")
            
            # Print execution result
            print(Style.BRIGHT + Fore.CYAN + f"\n{'=' * 50}")
            print(Fore.MAGENTA + f"SKELETON AGENT RESULT:")
            print(Fore.GREEN + f"{result['message']}")
            print(Style.BRIGHT + Fore.CYAN + f"{'=' * 50}\n")
            
            # Log the result
            if result["success"]:
                logger.info("Agent execution successful")
                logger.info(f"Result: {result['message'][:200]}...")
                if "metainfo" in result:
                    logger.info(f"Token usage: {result['metainfo'].get('total_tokens', 'N/A')}")
            else:
                logger.error(f"Agent execution failed: {result['message']}")
            
            # Return the full result to preserve structured data
            if isinstance(result, dict):
                # Return both the message and the full response if available
                if "response" in result:
                    return {
                        "message": result["message"],
                    }
                else:
                    return result
            else:
                return str(result)
                
        except Exception as e:
            error_message = f"Error executing SkeletonAgent: {str(e)}"
            logger.exception(f"Exception in AgentExecutorTool: {str(e)}")
            print(Style.BRIGHT + Fore.RED + error_message)
            return error_message

    async def _arun(self, input: str, metadata: Dict[str, Any] = {}):
        """Use the tool asynchronously."""
        return self._run(input, metadata)
