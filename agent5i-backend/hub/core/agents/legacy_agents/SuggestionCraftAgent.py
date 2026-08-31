from hub.core.prompt_hub.SuggestionCraftAgent import (PRODUCT_DESCRIPTION_REGENERATION_PROMPT,
                                                                               PRODUCT_SHORT_DESCRIPTION_REGENERATION_PROMPT,
                                                                               SYSTEM_PROMPT)
from langchain.prompts import ChatPromptTemplate
from langchain_community.callbacks import get_openai_callback
from hub.core.llm.base import get_llm_instance
from hub.config import LLM_METHOD, LLM_CONFIG
import ast

class SuggestionCraftAgent():
    def __init__(self, metadata = {}):
        super().__init__()
        
        self.model_name = metadata.get("model", "gpt-4o-mini")
        self.temperature = metadata.get("temperature", 0)
        self.user_id = metadata.get("user_id","")

        LLM_CONFIG[LLM_METHOD]['deployment_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['model_name'] = self.model_name
        LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = self.temperature
        
        self.llm = get_llm_instance(self.user_id, LLM_METHOD, **LLM_CONFIG[LLM_METHOD])
        
        self.product_desc_chain = ChatPromptTemplate.from_template(PRODUCT_DESCRIPTION_REGENERATION_PROMPT) | self.llm
        self.product_title_chain = ChatPromptTemplate.from_template(SYSTEM_PROMPT) | self.llm
        self.product_short_desc_chain = ChatPromptTemplate.from_template(PRODUCT_SHORT_DESCRIPTION_REGENERATION_PROMPT) | self.llm

        self.threshold = 8.5
        if "threshold" in metadata.keys():
            self.threshold = metadata["threshold"]
    
    def get_str_product_info(self, row):
        out = ""
        for k,v in row.items():
            if not str(k).startswith("generated_") and not str(k).endswith("_rules") and v and v != "nan":
                out += f"{k} : {v}\n"
        return out
    
    def get_row_out(self, row : dict):
        row_str = self.get_str_product_info(row)

        previous_title = row["generated_product_title"]
        title_score = row["generated_product_title_score"]
        title_suggestions = row["generated_product_title_suggestions"]

        previous_short_desc = row["generated_short_description"]
        short_desc_score = row["generated_product_short_description_score"]
        short_desc_suggestions = row["generated_product_short_description_suggestions"]

        previous_product_desc = row["generated_product_description"]
        product_desc_score = row["generated_product_description_score"]
        product_desc_suggestions = row["generated_product_short_description_suggestions"]
        
        if product_desc_score < self.threshold:
            row_product_description_after_suggestion = self.product_desc_chain.invoke({
                "product_info" : row_str,
                "previous_description" : previous_product_desc,
                "previous_score" : product_desc_score,
                "improvement_suggestions" : product_desc_suggestions
            }).content
        else:
            row_product_description_after_suggestion = previous_product_desc
        
        if short_desc_score < self.threshold:
            row_product_short_description_after_suggestion = self.product_short_desc_chain.invoke({
                "product_info" : row_str,
                "previous_description" : previous_short_desc,
                "previous_score" : short_desc_score,
                "improvement_suggestions" : short_desc_suggestions
            }).content
        else:
            row_product_short_description_after_suggestion = previous_short_desc
        
        if title_score < self.threshold:
            row_title_after_suggestion = self.product_title_chain.invoke({
                "product_info" : row_str,
                "previous_title" : previous_title,
                "previous_score" : title_score,
                "improvement_suggestions" : title_suggestions
            }).content
        else:
            row_title_after_suggestion = previous_title
        
        row_out = {k : v for k, v in row.items()}
        row_out["generated_product_title_with_suggestions"] = row_title_after_suggestion
        row_out["generated_short_description_with_suggestions"] = row_product_short_description_after_suggestion
        row_out["generated_product_description_with_suggestions"] = row_product_description_after_suggestion

        return row_out

    def execute(self, input, metadata = {}):
        if "data" in metadata.keys():
            complete_data = ast.literal_eval(metadata["data"])
        
        row_results = []

        with get_openai_callback() as cb:
            for i, row in enumerate(complete_data):
                row_results.append(self.get_row_out(row))
        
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

        result = {
            "success": True,
            "message": str(row_results),
            "metainfo": meta_info
        }

        return result
