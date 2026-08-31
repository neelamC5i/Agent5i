"""
Module Name: TranslatorAgent.py
Description: TranslatorAgent refactored to use a single LangChain create_agent.
"""

import ast
import copy
from langchain_core.messages import HumanMessage
from langchain_community.callbacks import get_openai_callback
from langchain.agents import create_agent

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.TranslatorAgent import (
    SYSTEM_PROMPT
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance

class TranslatorAgent:
    """
    Class for the TranslatorAgent using single LangChain create_agent.
    """

    def __init__(self, metadata={}):
        # ----- LLM Configuration -----
        # Handle model as either a dict (from workflow) or string (direct call)
        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o-mini")
        else:
            self.model_name = metadata.get("model", "gpt-4o-mini")
        
        self.temperature = metadata.get("temperature", 0)
        self.user_id = metadata.get("user_id", "")

        # Create a thread-safe copy of config to avoid race conditions
        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config['deployment_name'] = self.model_name
        llm_config['model_name'] = self.model_name
        llm_config['llm_kwargs']['temperature'] = self.temperature

        # Initialize LLM
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)
        
        # Check if LLM initialization was successful
        if self.llm is None:
            raise ValueError(
                f"Failed to initialize LLM for model '{self.model_name}'. "
                f"get_llm_instance returned None. Check LLM configuration, API keys, and environment variables."
            )

        # LangGraph: Single agent for all translation tasks
        self.tools = []
        self.translation_graph = create_agent(
            model=self.llm,
            tools=self.tools
        ).with_config({"recursion_limit": 10})

    # ---------- Helper Methods ----------

    def _translate_with_graph(self, input_text: str, data: str, history: list) -> str:
        """
        Generic translation helper using single LangChain agent:
        1. Send system prompt + input + data to agent
        2. Return translation results
        """
        # Build content for the agent
        user_input = f"System Instructions: {SYSTEM_PROMPT}\n\nInput: {input_text}"
        
        if data:
            user_input += f"\n\nData: {data}"

        # Call LangChain agent
        result = self.translation_graph.invoke({
            "messages": history + [HumanMessage(content=user_input)]
        })

        # Extract translation results
        translation_results = result["messages"][-1].content
        return translation_results

    # ---------- Main Execution Method ----------

    def execute(self, input, metadata={}):
        """
        Main execution method for translation tasks.
        """
        # Extract parameters
        history = metadata.get("chat_history", [])
        crawls = None

        if "data" in metadata.keys():
            crawls = ast.literal_eval(metadata["data"])
        
        # Process multiple documents if provided
        if crawls:
            with get_openai_callback() as cb:
                response = []

                for file in crawls:
                    # Translate each document using single agent
                    translation_result = self._translate_with_graph(input, file, history)
                    response.append(translation_result)

            meta_info = {
                "prompt_tokens": cb.prompt_tokens,
                "completion_tokens": cb.completion_tokens,
                "total_tokens": cb.total_tokens,
                "total_cost": cb.total_cost,
            }

            result = {
                "success": True,
                "message": str(response),
                "metainfo": meta_info
            }
            print(result["message"])
            return result
        else:
            # Single document translation
            with get_openai_callback() as cb:
                translation_result = self._translate_with_graph(input, None, history)
        
            meta_info = {
                "prompt_tokens": cb.prompt_tokens,
                "completion_tokens": cb.completion_tokens,
                "total_tokens": cb.total_tokens,
                "total_cost": cb.total_cost,
            }

            result = {
                "success": True,
                "message": translation_result,
                "metainfo": meta_info
            }

            print(result["message"])
            return result