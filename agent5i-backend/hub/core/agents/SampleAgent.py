# This is a sample file to help create agents.

"""
Module Name: SampleAgent.py
Description: This module contains the SampleAgent class.
"""

import copy
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, AIMessage, BaseMessage
from langchain_community.callbacks import get_openai_callback

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.SampleAgent import (
    SYSTEM_PROMPT
)

# Load tools
from hub.core.agenttools.GoogleSearchTool import (
    GoogleSearchTool
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance

class SampleAgent:
    """
    Class for the SampleAgent agent.
    """

    def __init__(self, metadata={}):

        # Handle model as either a dict (from workflow) or string (direct call)
        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o-mini")
        else:
            self.model_name = metadata.get("model", "gpt-4o-mini")
        
        self.user_id = metadata.get("user_id","")

        self.temperature = metadata.get("temperature", 0)

        # Create a thread-safe copy of config to avoid race conditions
        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config['deployment_name'] = self.model_name
        llm_config['model_name'] = self.model_name
        llm_config['llm_kwargs']['temperature'] = self.temperature

        self.tools = [GoogleSearchTool()]
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)
        
        # Check if LLM initialization was successful
        if self.llm is None:
            raise ValueError(
                f"Failed to initialize LLM for model '{self.model_name}'. "
                f"get_llm_instance returned None. Check LLM configuration, API keys, and environment variables."
            )

        # Create agent using create_agent (LangChain 1.0 pattern)
        self.agent = create_agent(
            model=self.llm,
            tools=self.tools,
            system_prompt=SYSTEM_PROMPT
        ).with_config({"recursion_limit": 10})

    def execute(self, input, metadata={}):
    
        # Convert chat history to messages format
        messages = []
        history = metadata.get("chat_history", [])

        # Convert history tuples to BaseMessage objects
        for msg in history:
            if isinstance(msg, BaseMessage):
                messages.append(msg)
            elif isinstance(msg, tuple) and len(msg) == 2:
                role, content = msg
                if role.lower() in ["user", "human"]:
                    messages.append(HumanMessage(content=content))
                elif role.lower() in ["assistant", "ai"]:
                    messages.append(AIMessage(content=content))
            elif isinstance(msg, dict):
                role = msg["type"]
                content = msg["content"]
                if role.lower() in ["user", "human"]:
                    messages.append(HumanMessage(content=content))
                elif role.lower() in ["assistant", "ai"]:
                    messages.append(AIMessage(content=content))
        
        # Add the current input
        messages.append(HumanMessage(content=input))

        with get_openai_callback() as cb:
            response = self.agent.invoke({"messages": messages})
            
        prompt_tokens = cb.prompt_tokens
        completion_tokens = cb.completion_tokens
        total_tokens = cb.total_tokens
        total_cost = cb.total_cost

        meta_info = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "total_cost": total_cost,
        }

        # Extract the final response from messages
        result_messages = response.get("messages", [])
        if result_messages:
            final_message = result_messages[-1]
            if hasattr(final_message, 'content'):
                output = final_message.content
            else:
                output = str(final_message)
        else:
            output = "No response generated."

        result = {
            "success": True,
            "message": output,
            "metainfo": meta_info
        }

        return result
    