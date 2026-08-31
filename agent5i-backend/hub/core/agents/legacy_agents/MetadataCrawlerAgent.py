"""
Module Name: MetadataCrawlerAgent.py
Description: MetadataCrawlerAgent refactored to use a single LangChain create_agent.
"""

import pandas as pd
import json
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field, create_model
from typing import List, Dict, Any
from langchain_community.callbacks import get_openai_callback
from langchain.agents import create_agent

from hub.config import LLM_METHOD, LLM_CONFIG
from hub.core.prompt_hub.MetadataCrawlerAgent import SYSTEM_PROMPT
from hub.core.agenttools.search_tools import SearchTool
from hub.core.llm.base import get_llm_instance


class MetadataCrawlerAgent:
    """
    Class for the MetadataCrawlerAgent using single LangChain create_agent.
    """

    def __init__(self, metadata={}):
        # ----- LLM Configuration -----
        self.model_name = metadata.get("model", "gpt-4o-mini")
        self.user_id = metadata.get("user_id", "")
        self.temperature = metadata.get("temperature", 0)

        # Configure LLM settings
        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature

        self.metadata = metadata
        
        # Initialize LLM
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

        # ✅ LangGraph: Single agent for all metadata crawling tasks
        self.tools = [SearchTool()]
        self.metadata_graph = create_agent(
            model=self.llm,
            tools=self.tools,
        )

        # Create Pydantic model for structured output
        self.MetadataModel = self.create_pydantic_model()
        print(type(self.MetadataModel))

        self.llm_with_structure = self.llm.with_structured_output(self.MetadataModel)

    def create_pydantic_model(self) -> Any:
        """Dynamically create a Pydantic class based on user-provided fields."""
        # TODO: metadata should flow dynamically from the user
        self.fields = {
            "narrative": {"type": str, "description": "A detailed summary or explanation of the storyline, message, or key elements of the advertisement."},
            "characters": {"type": List[str], "description": "Information about the people or characters involved (names, roles, demographics, etc.)."},
            "surroundings": {"type": str, "description": "Descriptions of the locations or environments shown (urban, rural, indoors, outdoors, etc.)."},
            "actions": {"type": str, "description": "Key actions or events happening in the ad (e.g., people interacting with a product)."},
            "mood": {"type": str, "description": "The emotional tone conveyed by the ad (e.g., humorous, serious, emotional)."},
            "language": {"type": List[str], "description": "Type of Languages present in the text"},
            "keywords": {"type": str, "description": "Important phrases, slogans, or brand messages from the ad."},
            "topic": {"type": str, "description": "What is the main topic in the text"},
            "brand": {"type": str, "description": "The name of the brand being advertised."},
            "product": {"type": str, "description": "Specific products or services highlighted in the ad."},
            "sentiment": {"type": str, "description": "What is the sentiment of the text: positive, negative or neutral"},
            "colors": {"type": str, "description": "Any mention of colors in the surroundings, products, or characters."},
            "objects": {"type": str, "description": "Descriptions of items, props, or other significant objects in the ad."},
        }
        
        field_definitions = {
            field_name: (field_info['type'], Field(description=field_info['description']))
            for field_name, field_info in self.fields.items()
        }
        
        return create_model('Metadata', **field_definitions)

    def _extract_metadata_with_graph(self, content: str, history: list) -> Any:
        """
        Generic metadata extraction helper using single LangGraph agent:
        1. Send system prompt + content to agent
        2. Extract structured metadata
        """
        # Build content for the agent
        user_input = f"System Instructions: {SYSTEM_PROMPT}\n\nContent to analyze:\n{content}"

        # Call LangGraph agent
        result = self.metadata_graph.invoke({
            "messages": history + [HumanMessage(content=user_input)]
        })

        # Get agent response
        agent_response = result["messages"][-1].content

        # Extract structured metadata
        structured_response = self.llm_with_structure.invoke([
            SystemMessage(content="Extract the following metadata from the analysis provided."),
            HumanMessage(content=agent_response)
        ])

        return structured_response

    def execute(self, input, metadata={}):
        """
        Main execution method for metadata extraction.
        """
        history = metadata.get("chat_history", [])
        
        with get_openai_callback() as cb:
            # Extract metadata using single agent
            structured_response = self._extract_metadata_with_graph(input, history)
        
        # Process results
        metadata_dict = structured_response.dict()
        for column_name, column_value in metadata_dict.items():
            print(f"{column_name}: {column_value}")

        # Convert the response to a dictionary
        dict_data = {key: getattr(structured_response, key) for key in self.fields.keys()}
        
        meta_info = {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": cb.total_cost,
        }

        result = {
            "success": True,
            "message": str(dict_data),
            "metainfo": meta_info
        }

        return result