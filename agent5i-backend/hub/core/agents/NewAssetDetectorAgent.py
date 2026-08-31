# This is a sample file to help create agents.

"""
Module Name: NewAssetDetectorAgent.py
Description: This module contains the NewAssetDetectorAgent class.
"""

import ast, copy, re
from typing import Dict, Any
from tqdm import tqdm
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from pydantic import Field, create_model
from langchain_community.callbacks import get_openai_callback

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.NewAssetDetectorAgent import (
    SYSTEM_PROMPT
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance

class NewAssetDetectorAgent:
    """
    Class for the NewAssetDetectorAgent.
    A generic New Asset Detector that works with any dataset using column names specified in metadata.
    """

    def __init__(self, metadata: Dict[str, Any] = {}):
        if isinstance(metadata.get("model"), dict):
            self.model_name = metadata["model"].get("input", "gpt-4o")
        else:
            self.model_name = metadata.get("model", "gpt-4o")
        self.temperature = metadata.get("temperature", 0)
        self.user_id = metadata.get("user_id","")

        # Get fields from metadata
        self.fields = self.parse_output(metadata, {})

        # Create a thread-safe copy of config to avoid race conditions
        llm_config = copy.deepcopy(LLM_CONFIG[LLM_METHOD])
        llm_config['deployment_name'] = self.model_name
        llm_config['model_name'] = self.model_name
        llm_config['llm_kwargs']['temperature'] = self.temperature
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **llm_config)

        self.MEMORY_KEY = "chat_history"

        # Format system prompt
        self.NEW_ASSET_PROMPT = self.parse_prompt(metadata, SYSTEM_PROMPT)
        
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.NEW_ASSET_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "Content: {input}"),
                ("human", "Asset String: {asset_string}")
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

            return output_fields
        except (ValueError, TypeError):
            return default

    def create_pydantic_model(self) -> Any:
        """
        Dynamically create a Pydantic class based on user-provided fields.
        
        Returns:
        - A Pydantic model class.
        """
        field_definitions = {
            field_name: (field_info['type'], Field(description=field_info['description']))
            for field_name, field_info in self.fields.items()
        }
        
        return create_model('Metadata', **field_definitions)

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
            # Regex to convert Python type strings like "<class 'int'>" into just "int"
            cleaned_value = re.sub(r"<class '(\w+)'>", r"\1", str(value))
            # Adds quotes around type values in JSON-like strings. e.g. {"type": int} -> {"type": "int"}
            cleaned_value = re.sub(r'"type":\s*(\w+)', lambda m: f'"type": "{m.group(1)}"', cleaned_value)
            return ast.literal_eval(cleaned_value)
        except (ValueError, SyntaxError):
            # If literal_eval fails, check if it's a comma-separated or space-separated string
            if ',' in value:
                return [item.strip() for item in value.split(',')]
            elif ' ' in value:
                return value.split()
            return default

    def execute(self, input: str, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the new asset detector on the input data.
        
        Args:
        - input: The input content to check
        - metadata: Dictionary containing:
            - chat_history: Chat history for context
            - data: List of documents to process (optional)
            - asset_string: String to search for assets
            - column_names: String representation of list of column names to use for content
            - check_fields: List of field names to check from the previous agent's results
        
        Returns:
        - Dictionary containing the results and metadata
        """
        history = metadata.get("chat_history", [])
        crawls = self.parse_literal(metadata.get("data", "None"), None)

        if crawls:
            asset_string = self.parse_literal(metadata.get("asset_string", "[]"), [])
            column_names = self.parse_literal(metadata.get("column_names", "[]"), [])
            check_fields = self.parse_literal(metadata.get("check_fields", "[]"), [])
            
            with get_openai_callback() as cb:
                response = []
                
                # Pre-filter documents that pass checks to calculate total iterations
                passing_docs = [doc for doc in crawls if all(doc.get(field, 'False') == 'True' for field in check_fields)]
                total_iterations = len(passing_docs) * len(asset_string) if passing_docs else len(crawls)
                
                with tqdm(total=total_iterations, desc="Processing documents") as pbar:
                    for document in crawls:
                        # Check if the document passed the previous agent's checks
                        passed_checks = all(document.get(field, 'False') == 'True' for field in check_fields)

                        if passed_checks:
                            for string in asset_string:
                                if not column_names:
                                    input_content = ' '.join(str(value) for value in document.values() if value is not None)
                                else:
                                    input_content = ' '.join(str(document.get(col, '')) for col in column_names)
                                
                                result = self.model.invoke({"input": input_content, "asset_string": string, "chat_history": history})
                                
                                dict_data = {key: getattr(result, key) for key in self.fields.keys()}
                                dict_data.update(document)
                                
                                response.append(dict_data)
                                pbar.update(1)
                        else:
                            # If the document didn't pass the previous checks, add it to the response without evaluation
                            dict_data = {
                                field_name: [] if field_info['type'] == list else "False"
                                for field_name, field_info in self.fields.items()
                            }
                            dict_data.update(document)
                            
                            response.append(dict_data)
                            if not passing_docs:  # Only update progress if no docs passed checks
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
            # Handle single document case
            asset_string = metadata.get("asset_string", '')
            with get_openai_callback() as cb:
                response = self.model.invoke({"input": input, "asset_string": asset_string, "chat_history": history})
            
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
