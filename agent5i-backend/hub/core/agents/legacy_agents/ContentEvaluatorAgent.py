"""
Module Name: ContentEvaluatorAgent.py
Description: ContentEvaluatorAgent refactored to use a single LangChain create_agent.
"""

from hub.core.prompt_hub.ContentEvaluatorAgent import (
    SYSTEM_PROMPT,
    PRODUCT_TITLE_EVALUATION_PROMPT,
    SHORT_DESCRIPTION_EVALUATION_PROMPT,
    PRODUCT_DESCRIPTION_BASE_RULES,
    PRODUCT_TITLE_BASE_RULES,
    SHORT_DESCRIPTION_BASE_RULES,
)
from pydantic import BaseModel, Field
from hub.config import LLM_METHOD, LLM_CONFIG
from hub.core.llm.base import get_llm_instance
from langchain_community.callbacks import get_openai_callback
from langchain_core.messages import HumanMessage, SystemMessage
from langchain.agents import create_agent
from hub.core.agenttools.search_tools import SearchTool
import ast


class OutputFormat(BaseModel):
    suggestions: str = Field(description="Suggestions Provided")
    score: float = Field(description="Score provided")


class ContentEvaluatorAgent:
    def __init__(self, metadata={}):
        # ----- LLM config -----
        self.model_name = metadata.get("model", "gpt-4o-mini")
        self.user_id = metadata.get("user_id", "")
        self.temperature = metadata.get("temperature", 0)

        # Mutate config for this run
        LLM_CONFIG[LLM_METHOD]["deployment_name"] = self.model_name
        LLM_CONFIG[LLM_METHOD]["model_name"] = self.model_name
        LLM_CONFIG[LLM_METHOD]["llm_kwargs"]["temperature"] = self.temperature

        # Main LLM
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

        # ✅ LangGraph: one agent (ReAct-style, can use SearchTool if needed later)
        self.tools = [SearchTool()]
        self.eval_graph = create_agent(
            model=self.llm,
            tools=self.tools,
        )

        # Structured output extractor (used AFTER agent response)
        self.llm_with_structure = self.llm.with_structured_output(OutputFormat)

    # ---------- Helpers ----------

    def get_str_product_info(self, row):
        """Convert row dict → nice text, ignoring generated_* and *_rules fields."""
        out = ""
        for k, v in row.items():
            if not str(k).startswith("generated_") and not str(k).endswith("_rules") and v and v != "nan":
                out += f"{k} : {v}\n"
        return out

    def _eval_with_graph(self, system_prompt: str, body_text: str) -> OutputFormat:
        """
        Generic helper:
        1. Send instructions + body_text to LangGraph agent.
        2. Use structured LLM to extract suggestions + score.
        """
        # 1) Build content for the agent
        user_input = f"System Instructions: {system_prompt}\n\n{body_text}"

        # 2) Call LangGraph agent (sync invoke)
        result = self.eval_graph.invoke(
            {"messages": [HumanMessage(content=user_input)]}
        )

        agent_text = result["messages"][-1].content

        # 3) Extract structured fields (suggestions, score)
        structured = self.llm_with_structure.invoke(
            [
                SystemMessage(
                    content="Read the evaluation and return suggestions and a numeric score."
                ),
                HumanMessage(content=agent_text),
            ]
        )

        return structured

    # ---------- Core row evaluation ----------

    def evaluate_row(
        self,
        row,
        product_title_evaluation_rules,
        short_description_evaluation_rules,
        product_description_evaluation_rules,
    ):
        # Base info
        product_info = self.get_str_product_info(row)
        product_title = row["generated_product_title"]
        short_description = row["generated_short_description"]
        product_description = row["generated_product_description"]

        # ----- 1) Title evaluation -----
        title_body = (
            f"Product Info:\n{product_info}\n\n"
            f"Generated Title:\n{product_title}\n\n"
            f"Evaluation Rules:\n{product_title_evaluation_rules}"
        )

        title_structured = self._eval_with_graph(
            PRODUCT_TITLE_EVALUATION_PROMPT,
            title_body,
        )

        # ----- 2) Full description evaluation -----
        desc_body = (
            f"Product Info:\n{product_info}\n\n"
            f"Generated Product Description:\n{product_description}\n\n"
            f"Evaluation Rules:\n{product_description_evaluation_rules}"
        )

        desc_structured = self._eval_with_graph(
            SYSTEM_PROMPT,
            desc_body,
        )

        # ----- 3) Short description evaluation -----
        short_desc_body = (
            f"Product Info:\n{product_info}\n\n"
            f"Generated Short Description:\n{short_description}\n\n"
            f"Evaluation Rules:\n{short_description_evaluation_rules}"
        )

        short_desc_structured = self._eval_with_graph(
            SHORT_DESCRIPTION_EVALUATION_PROMPT,
            short_desc_body,
        )

        # ----- 4) Build final row result -----
        row_result = {k: v for k, v in row.items()}

        row_result["generated_product_title_score"] = title_structured.score
        row_result["generated_product_title_suggestions"] = title_structured.suggestions

        row_result["generated_product_description_score"] = desc_structured.score
        row_result[
            "generated_product_description_suggestions"
        ] = desc_structured.suggestions

        row_result["generated_product_short_description_score"] = (
            short_desc_structured.score
        )
        row_result[
            "generated_product_short_description_suggestions"
        ] = short_desc_structured.suggestions

        return row_result

    # ---------- Main execute ----------

    def execute(self, input, metadata):
        # Load product data
        if "data" in metadata.keys():
            product_info = ast.literal_eval(metadata["data"])
        else:
            raise ValueError("Product Info cannot be found.")

        # Rules (with fallbacks)
        if "product_title_evaluation_rules" in metadata.keys():
            product_title_evaluation_rules = metadata["product_title_evaluation_rules"]
        else:
            product_title_evaluation_rules = PRODUCT_TITLE_BASE_RULES

        if "short_description_evaluation_rules" in metadata.keys():
            short_description_evaluation_rules = metadata[
                "short_description_evaluation_rules"
            ]
        else:
            short_description_evaluation_rules = SHORT_DESCRIPTION_BASE_RULES

        if "product_description_evaluation_rules" in metadata.keys():
            product_description_evaluation_rules = metadata[
                "product_description_evaluation_rules"
            ]
        else:
            product_description_evaluation_rules = PRODUCT_DESCRIPTION_BASE_RULES

        results = []

        # Track token usage
        with get_openai_callback() as cb:
            for row in product_info:
                row_out = self.evaluate_row(
                    row,
                    product_title_evaluation_rules,
                    short_description_evaluation_rules,
                    product_description_evaluation_rules,
                )
                results.append(row_out)

        meta_info = {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": cb.total_cost,
        }

        result = {
            "success": True,
            "message": str(results),
            "metainfo": meta_info,
        }

        return result
