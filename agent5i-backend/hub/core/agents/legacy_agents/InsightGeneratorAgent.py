import ast
import re
from typing import List, Dict, Any, Optional
from tqdm import tqdm
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.pydantic_v1 import BaseModel, Field, create_model
from langchain_community.callbacks import get_openai_callback

from hub.config import (
    LLM_METHOD,
    LLM_CONFIG,
)

# Load custom prompt for the Agent
from hub.core.prompt_hub.InsightGeneratorAgent import (
    SYSTEM_PROMPT 
)

# Load tools agent
from hub.core.agenttools.search_tools import (
    SearchTool
)

# Load LLM model instance
from hub.core.llm.base import get_llm_instance


class InsightGeneratorAgent:
    def __init__(self, metadata: Dict[str, Any] = {}):
        self.model_name = metadata.get("model", "gpt-4o-mini")
        self.temperature = metadata.get("temperature", 0)
        self.fields = self.parse_output(metadata, {})
        self.scope =  metadata.get("scope", " ")
        self.user_id = metadata.get("user_id","")


        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature

        self.tools = [SearchTool()]
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

        self.MEMORY_KEY = "chat_history"
        
        self.INSIGHT_PROMPT = self.parse_prompt(metadata, SYSTEM_PROMPT.format(scope = self.scope))
        #SYSTEM_PROMPT.format(scope=self.scope)
        self.prompt = ChatPromptTemplate.from_messages(
            [
                ("system", self.INSIGHT_PROMPT),
                MessagesPlaceholder(variable_name=self.MEMORY_KEY),
                ("human", "Content: {input}"),
                ("human", "Content: {data}"),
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
        Dynamically create a Pydantic class to support multiple insights.
        
        Returns:
        - A Pydantic model class.
        """
        # self.fields = {
        #     "Insights": {"type": List[str], "description": "A list of insights extracted from the data"},
        # }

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

    def execute(self, input, metadata: Dict[str, Any] = {}) -> Dict[str, Any]:
        """
        Execute the insight generator on the input data.
        
        Args:
        - input: The input data
        - metadata: Dictionary containing:
            - chat_history: Chat history for context
            - data: List of data KPI to generate insights
            - cols: The additional columns required in the output
            - query: The query executed to get the data
        
        Returns:
        - Dictionary containing multiple insights and metadata
        """
        history = metadata.get("chat_history", [])
        retrieved_data = self.parse_literal(metadata.get("data", "None"), None)
        cols = self.parse_literal(metadata.get("columns", "None"), None)
        query = self.parse_literal(metadata.get("query", "None"), None)

        if retrieved_data:
            with get_openai_callback() as cb:
                response = []
                if isinstance(retrieved_data, list) and all(isinstance(doc, dict) for doc in retrieved_data):
                    retrieved_data = [retrieved_data]  
                total_docs = len(retrieved_data)

                with tqdm(total=total_docs, desc="Processing documents") as pbar:
                    for docs in retrieved_data:
                        input_content = ' '.join(f"{key}: {value}" for doc in docs for key, value in doc.items() if value is not None)
                        result = self.model.invoke({"data": input_content, "chat_history": history, "input": input})
                        insights_list = getattr(result, "Insight", [])
                        html_list = getattr(result, "html",[])
                        if len(insights_list) != len(html_list):
                            raise ValueError("Mismatch: 'Insight' and 'html' lists must have the same length.")
                        for insight, has_html in zip(insights_list, html_list):
                            dict_data = {"Insight": insight, "HasHTML": has_html}  # Add both insight and HTML flag
                            
                            if cols:
                                dict_data.update(cols)
                                if "query" in cols:
                                    dict_data["query"] = query
                                    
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


 