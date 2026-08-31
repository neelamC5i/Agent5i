from dotenv import load_dotenv
load_dotenv()

from langchain.pydantic_v1 import BaseModel, Field
from langchain_community.callbacks import get_openai_callback
from hub.core.llm.base import get_llm_instance
from hub.config import LLM_METHOD, LLM_CONFIG
from langchain.prompts import ChatPromptTemplate
from hub.core.prompt_hub.AgentEvaluatorDecoratorTool import eval_decorator_prompt

# Score the Output of the Agent and Provide Suggestions to improve.
class Score(BaseModel):
    score : float = Field(description = "Score of the output out of 10.")
    suggestions : str = Field(description = "Suggestions to improve the output.")


# Main Decorator method
def AgentEvaluatorDecoratorTool(num_iterations : int = 2, score_threshold : float = 8.5, switch : bool = False):
    # Decorator to be returned, contains the class that will act as new class. Inputs the class to which decorator is applied.
    def decorator(cls):
        # Inherits from the Class on which decorator is applied.
        class wrapper(cls):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)

            def execute(self, input = "", metadata = {}):
                if metadata == {}:
                    try:
                        metadata = self.metadata
                    except:
                        print("Passing Empty metadata.")
                
                if len(input) == 0:
                    try:
                        input = self.input
                    except:
                        input = ""
                
                if switch is False:
                    return super().execute(metadata = metadata, input = input)
                
                model_name = metadata.get("model", "gpt-4o-mini")
                temperature = metadata.get("temperature", 0)
                LLM_CONFIG[LLM_METHOD]['deployment_name'] = model_name
                LLM_CONFIG[LLM_METHOD]['model_name'] = model_name
                LLM_CONFIG[LLM_METHOD]['llm_kwargs']['temperature'] = temperature
                llm = get_llm_instance(LLM_METHOD, **LLM_CONFIG[LLM_METHOD])

                not_inputs = {"intention", "model_name", "temperature"}
                result = ""
                score = 0.0
                suggestions = ""
                curr_iteration = 0

                max_score = 0.0
                max_score_suggestions = ""
                prev_result = None

                with get_openai_callback() as cb:
                    while score < score_threshold and curr_iteration < num_iterations:
                        if isinstance(metadata, dict):
                            intention = metadata.get("intention", "The output should be relevant and coherent.")
                            inputs = {k : v for k, v in metadata.items() if k not in not_inputs}

                            # Execute the Super class metdata to first retrieve its output so that we can provide score and suggestions to it.
                            result = super().execute(metadata = metadata)
                            
                            chain = ChatPromptTemplate.from_template(eval_decorator_prompt) | llm.with_structured_output(Score)
                            out = chain.invoke({"inputs" : inputs,"intention" : intention, "result" : result["message"]})
                            score = out.score
                            suggestions = out.suggestions


                            if max_score <= score:
                                # Updated the new result with scores and suggestions keys.
                                max_score = score
                                max_score_suggestions = max_score
                                result["metainfo"]["score"] = score
                                result["metainfo"]["suggestions"] = max_score_suggestions
                                # Adds score and suggestions to metadata as input to the Agent so if Agent wants, it can use these keys to improve its output. 
                                metadata.update({"score" : score, "suggestions" : suggestions})
                            else:
                                result = prev_result
                                result["metainfo"]["score"] = score
                                result["metainfo"]["suggestions"] = max_score_suggestions
                                metadata.update({"score" : score, "suggestions" : suggestions})
                            
                            prev_result = result
                            curr_iteration += 1
                
                prompt_tokens = cb.prompt_tokens
                completion_tokens = cb.completion_tokens
                total_tokens = cb.total_tokens
                total_cost = cb.total_cost

                meta_info = {
                    "prompt_tokens": result["metainfo"]["prompt_tokens"] + prompt_tokens,
                    "completion_tokens": result["metainfo"]["completion_tokens"] + completion_tokens,
                    "total_tokens": result["metainfo"]["total_tokens"] + total_tokens,
                    "total_cost": result["metainfo"]["total_cost"] + total_cost,
                    "score" : score,
                    "suggestions" : suggestions
                }
                result["metainfo"] = meta_info
                return result
        return wrapper
    return decorator