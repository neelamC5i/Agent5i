"""
Module Name: InvoiceGeneratorAgent.py
Description: This module contains the InvoiceGeneratorAgent class for generating invoices for defaulter customers.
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
from hub.core.prompt_hub.InvoiceGeneratorAgent import (
    SYSTEM_PROMPT
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance

class InvoiceGeneratorAgent:
    """
    Class for the InvoiceGeneratorAgent.
    Generates invoices for defaulter customers using existing data.
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        self.model_name = metadata.get("model", "gpt-4")
        self.temperature = metadata.get("temperature", 0)
        
        # Get fields from metadata
        self.fields = self.parse_output(metadata, {})
        self.user_id = metadata.get("user_id","")


        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature

        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])
        self.MEMORY_KEY = "chat_history"

        # Format system prompt with rules
        self.INVOICE_PROMPT = self.parse_prompt(metadata, SYSTEM_PROMPT)
        
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.INVOICE_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "Defaulter Data: {input}")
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
        
        return create_model('InvoiceMetadata', **field_definitions)

    def execute(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Generate invoices for defaulter customers.
        
        Args:
        - input: The defaulter data to process
        - metadata: Dictionary containing:
            - chat_history: Chat history for context
            - data: List of defaulter records to process (optional)
        
        Returns:
        - Dictionary containing the results and metadata
        """
        history = metadata.get("chat_history", [])
        defaulter_records = self.parse_literal(metadata.get("data", "[]"), [])

        if defaulter_records:
            column_names = self.parse_literal(metadata.get("column_names", "[]"), [])
            check_fields = self.parse_literal(metadata.get("check_fields", "[]"), [])
            with get_openai_callback() as cb:
                response = []
                # Pre-filter records that pass checks to calculate total iterations
                passing_records = [rec for rec in defaulter_records if all(rec.get(field, 'False') == 'True' for field in check_fields)]
                total_iterations = len(passing_records) if passing_records else len(defaulter_records)

                with tqdm(total=total_iterations, desc="Generating invoices") as pbar:
                    for record in defaulter_records:
                        # Check if the record passed the previous agent's checks
                        passed_checks = all(record.get(field, 'False') == 'True' for field in check_fields)

                        if passed_checks:
                            # Convert record to string format
                            if not column_names:
                                input_content = ' '.join(str(value) for value in record.values() if value is not None)
                            else:
                                input_content = ' '.join(f"{col}: {record.get(col, '')}" for col in column_names)
                            
                            result = self.model.invoke({"input": input_content, "chat_history": history})
                            
                            dict_data = {key: getattr(result, key) for key in self.fields.keys()}
                            dict_data.update(record)
                            
                            response.append(dict_data)
                            pbar.update(1)
                        else:
                            # If the record didn't pass the previous checks, add it to the response without generating invoice
                            dict_data = {}
                            for field_name, field_info in self.fields.items():
                                dict_data[field_name] = None
                            dict_data.update(record)
                            
                            response.append(dict_data)
                            if not passing_records:  # Only update progress if no records passed checks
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
            # Handle single defaulter case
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
