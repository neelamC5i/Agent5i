"""
Module Name: DefaulterCheckerAgent.py
Description: This module contains the DefaulterCheckerAgent class for checking unreturned products.
"""

import ast
import re
from typing import Dict, Any
from tqdm import tqdm
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.pydantic_v1 import Field, create_model
from langchain_community.callbacks import get_openai_callback

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.DefaulterCheckerAgent import (
    SYSTEM_PROMPT
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance

class DefaulterCheckerAgent:
    """
    Class for the DefaulterCheckerAgent.
    Checks if a customer has not returned their products.
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        self.model_name = metadata.get("model", "gpt-4")
        self.temperature = metadata.get("temperature", 0)
        self.user_id = metadata.get("user_id","")
        # Get fields from metadata
        self.fields = self.parse_output(metadata, {})

        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature

        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])
        self.MEMORY_KEY = "chat_history"

        # Format system prompt with rules
        self.CHECKER_PROMPT = self.parse_prompt(metadata, SYSTEM_PROMPT)
        
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.CHECKER_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "Customer History: {input}")
            ]
        )

        self.MetadataModel = self.create_pydantic_model()
        self.llm_with_structure = self.llm.with_structured_output(self.MetadataModel)
        self.model = self.prompt | self.llm_with_structure

    def parse_prompt(self, metadata: Dict[str, Any], prompt) -> str:
        """
        Parse the system prompt from metadata.
        
        Args:
        - metadata: The metadata to parse
        
        Returns:
        - The formatted system prompt
        """
        rules = self.parse_literal(metadata.get("rules", "[]"), [])
        
        for rule in rules:
            prompt += f"\n{rule['rulename']}: {rule['ruleDescription']}"
        
        return prompt

    def parse_output(self, metadata: Dict[str, Any], default: Any) -> Dict[str, Any]:
        """
        Parse the outputType metadata into a dictionary.
        
        Args:
        - metadata: The metadata to parse
        - default: The default value to return if parsing fails
        
        Returns:
        - The parsed outputType metadata or the default value
        """
        try:
            output_type = self.parse_literal(metadata.get("outputType", "[]"), [])
            output_fields = {}
            
            for field in output_type:
                output_fields[field["outputKey"]] = {
                    "type": field["outputKeyType"],
                    "description": field["outputDescription"]
                }

            return output_fields if output_fields else default
        except (ValueError, TypeError):
            return default

    def parse_literal(self, value: str, default: Any) -> Any:
        """
        Parse a string value into a Python object.
        
        Args:
        - value: The string value to parse
        - default: The default value to return if parsing fails
        
        Returns:
        - The parsed Python object or the default value
        """
        try:
            # Handle type references in the string
            cleaned_value = re.sub(r"<class '(\w+)'>", r"\1", str(value))
            cleaned_value = re.sub(r'"type":\s*(\w+)', lambda m: f'"type": "{m.group(1)}"', cleaned_value)
            return ast.literal_eval(cleaned_value)
        except (ValueError, SyntaxError):
            if ',' in value:
                return [item.strip() for item in value.split(',')]
            elif ' ' in value:
                return value.split()
            return default

    def create_pydantic_model(self) -> Any:
        """
        Create a Pydantic model for structured output.
        
        Returns:
        - A Pydantic model class.
        """
        field_definitions = {
            field_name: (field_info['type'], Field(description=field_info['description']))
            for field_name, field_info in self.fields.items()
        }
        
        return create_model('DefaulterMetadata', **field_definitions)

    def execute(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the defaulter checker on the customer history.
        
        Args:
        - input: The customer history to analyze
        - metadata: Dictionary containing:
            - chat_history: Chat history for context
            - data: List of customer histories to process (optional)
        
        Returns:
        - Dictionary containing the results and metadata
        """
        history = metadata.get("chat_history", [])
        customer_histories = self.parse_literal(metadata.get("data", "[]"), [])

        if customer_histories:
            column_names = self.parse_literal(metadata.get("column_names", "[]"), [])
            with get_openai_callback() as cb:
                response = []
                with tqdm(total=len(customer_histories), desc="Processing customer histories") as pbar:
                    for history_record in customer_histories:
                        # Convert record to string format
                        if not column_names:
                            input_content = ' '.join(str(value) for value in history_record.values() if value is not None)
                        else:
                            input_content = ' '.join(f"{col}: {history_record.get(col, '')}" for col in column_names)
                        
                        result = self.model.invoke({"input": input_content, "chat_history": history})
                        
                        dict_data = {key: getattr(result, key) for key in self.fields.keys()}
                        dict_data.update(history_record)
                        
                        response.append(dict_data)
                        pbar.update(1)
            
            meta_info = {
                "prompt_tokens": cb.prompt_tokens,
                "completion_tokens": cb.completion_tokens,
                "total_tokens": cb.total_tokens,
                "total_cost": cb.total_cost
            }

            result = {
                "success": True,
                "message": str(response),
                "metainfo": meta_info
            }

            return result
        else:
            # Handle single customer case
            with get_openai_callback() as cb:
                response = self.model.invoke({"input": input, "chat_history": history})
            
            dict_data = {key: getattr(response, key) for key in self.fields.keys()}
            
            meta_info = {
                "prompt_tokens": cb.prompt_tokens,
                "completion_tokens": cb.completion_tokens,
                "total_tokens": cb.total_tokens,
                "total_cost": cb.total_cost
            }

            result = {
                "success": True,
                "message": str(dict_data),
                "metainfo": meta_info
            }

            return result
