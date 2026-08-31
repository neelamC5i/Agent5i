"""
Module Name: ContentGeneratorAgent.py
Description: ContentGeneratorAgent refactored to use a single LangChain create_agent.
"""

from hub.core.prompt_hub.ContentGeneratorAgent import PRODUCT_DESCRIPTION_PROMPT, SYSTEM_PROMPT, SHORT_DESCRIPTION_PROMPT
from langchain_community.callbacks import get_openai_callback
from hub.core.llm.base import get_llm_instance
from hub.config import LLM_METHOD, LLM_CONFIG
from langchain_core.messages import HumanMessage
from langchain.agents import create_agent
from hub.core.agenttools.search_tools import SearchTool
import ast


class ContentGeneratorAgent:
    def __init__(self, metadata={}):
        # ----- LLM Configuration -----
        self.model_name = metadata.get("model", "gpt-4o-mini")
        self.user_id = metadata.get("user_id", "")
        self.temperature = metadata.get("temperature", 0)

        # Configure LLM settings
        LLM_CONFIG[LLM_METHOD]["deployment_name"] = self.model_name
        LLM_CONFIG[LLM_METHOD]["model_name"] = self.model_name
        LLM_CONFIG[LLM_METHOD]["llm_kwargs"]["temperature"] = self.temperature

        # Initialize LLM
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

        # ✅ LangGraph: Single agent for all content generation tasks
        self.tools = [SearchTool()]
        self.content_graph = create_agent(
            model=self.llm,
            tools=self.tools,
        )

    # ---------- Helper Methods ----------

    def get_str_format(self, row):
        """Convert row dictionary to formatted text."""
        out = ""
        for k, v in row.items():
            if v and v != "nan":
                out += f"{k} : {v}\n"
        return out

    def _generate_with_graph(self, system_prompt: str, product_info: str) -> str:
        """
        Generic content generation helper:
        1. Send system prompt + product info to LangGraph agent
        2. Return generated content
        """
        # Build content for the agent
        user_input = f"System Instructions: {system_prompt}\n\nProduct Info:\n{product_info}"

        # Call LangGraph agent
        result = self.content_graph.invoke(
            {"messages": [HumanMessage(content=user_input)]}
        )

        # Extract generated content
        generated_content = result["messages"][-1].content
        return generated_content

    # ---------- Core Content Generation ----------

    def get_row_out(self, row: dict, rules: dict = None):
        """
        Generate all content types for a single product row using single agent.
        """
        # Get formatted product info
        row_str = self.get_str_format(row)

        # ----- 1) Product Description Generation -----
        row_product_description = self._generate_with_graph(
            PRODUCT_DESCRIPTION_PROMPT,
            row_str
        )

        # ----- 2) Product Title Generation -----
        row_product_title = self._generate_with_graph(
            SYSTEM_PROMPT,
            row_str
        )

        # ----- 3) Short Description Generation -----
        row_product_short_description = self._generate_with_graph(
            SHORT_DESCRIPTION_PROMPT,
            row_str
        )

        # Build result
        row_out = {k: v for k, v in row.items()}
        row_out["generated_product_title"] = row_product_title
        row_out["generated_short_description"] = row_product_short_description
        row_out["generated_product_description"] = row_product_description

        return row_out

    # ---------- Main Execution Method ----------

    def execute(self, input, metadata={}):
        """
        Main execution method for content generation.
        """
        # Load product data
        if "data" in metadata.keys():
            product_info = ast.literal_eval(metadata["data"])
        else:
            raise ValueError("Product data not found in metadata.")

        # Process all products
        row_results = []
        
        with get_openai_callback() as cb:
            for i, row in enumerate(product_info):
                row_results.append(self.get_row_out(row))

        # Compile metadata
        meta_info = {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": cb.total_cost,
        }

        # Return results
        result = {
            "success": True,
            "message": str(row_results),
            "metainfo": meta_info,
        }

        return result