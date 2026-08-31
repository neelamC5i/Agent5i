from hub.config import LLM_METHOD, LLM_CONFIG
from hub.core.llm.base import get_llm_instance
from langchain.prompts import ChatPromptTemplate
from langchain.pydantic_v1 import BaseModel, Field
from langchain_community.callbacks import get_openai_callback
from pathlib import Path
from hub.core.prompt_hub.ExtractDataFromTextTool import (extract_data_from_text_prompt,
                                                         plot_generation_prompt,
                                                         try_again_plot,
                                                         code_extraction_prompt)

class Code(BaseModel):
    code : str = Field("The executable code without any ```` or ```python or headers or footers.")

AZURE_O3_API_DEPLOYMENT = ""
AZURE_O3_API_VERSION = ""
AZURE_O3_API_KEY = ""
AZURE_O3_API_ENDPOINT = ""


AZURE_O3_PREVIEW_CONFIG = {
    "azure_deployment" : AZURE_O3_API_DEPLOYMENT,
    "api_version" : AZURE_O3_API_VERSION,
    "api_key" : AZURE_O3_API_KEY,
    "azure_endpoint" : AZURE_O3_API_ENDPOINT,
    "temperature" : 1.0
}


from langchain_openai import AzureChatOpenAI


def ExtractDataFrameFromTextTool(metadata = {}):
    data = metadata.get("text", "NO INFO PROVIDED")
    df_save_folder = metadata.get("df_save_folder", "df_created_folder")
    verbose = metadata.get("verbose", "False")
    create_plots = metadata.get("create_plots", False)
    create_plots_save_path = metadata.get("create_plots_save_path", "df_plots")

    if verbose:
        print(f"Input Data : {data[: 50]}")
    
    llm_method = metadata.get("llm_method", LLM_METHOD)
    # llm = get_llm_instance(llm_method = llm_method, **LLM_CONFIG[llm_method])
    llm_4o = get_llm_instance(llm_method = "azure_chatgpt", **LLM_CONFIG["azure_chatgpt"])
    llm = AzureChatOpenAI(**AZURE_O3_PREVIEW_CONFIG)

    with get_openai_callback() as cb:
        if llm_method != "azure_gpt_o1":
            chain = ChatPromptTemplate.from_template(extract_data_from_text_prompt) | llm
            out = chain.invoke({"INFO" : data}).content
        else:
            chain = ChatPromptTemplate.from_template(extract_data_from_text_prompt) | llm
            out = chain.invoke({"INFO" : data}).content
            code_extraction_chain = ChatPromptTemplate.from_template(code_extraction_prompt) | llm_4o.with_structured_output(Code)
            out = code_extraction_chain.invoke({"text" : out}).code

        if verbose: 
            print(f"DF CODE : \n{out}\n\n")
        
        if out.startswith("```"):
            out = "\n".join(out.split("\n")[1 : -1])
    
        dfs = None
        df_save_path = Path("./static") / df_save_folder
        df_save_path.mkdir(parents = True, exist_ok = True)

        if verbose:
            print(f"Save folder path: {df_save_path}")

        num_saved = 0
        message = ""
        df_names = []

        try:
            namespace = {}
            exec(out, globals(), namespace)
            dfs = namespace["dfs"]
            for df_name, df in dfs:
                df_name_save = "_".join(df_name.split(" "))
                df_path = df_save_path / f"{df_name_save}.csv"
                df_names.append(str(df_path))
                df.to_csv(df_path)
                if verbose:
                    print(f"{df_name} saved to {df_path}")
                num_saved += 1
            message = "Saved all Dataframes successfully."
        except Exception as e:
            print(f"Unable to fetch info from output due to issue : {e}.\n\nThe current output is {out}. Returning None in Dataframe")
            message = f"Unable to fetch info from output due to issue : {e}.\n\nThe current output is {out}. Returning None in Dataframe"
        
        
        message += f"\nSaved {num_saved} dataframes"
        
        if verbose:
            print(message)

        plot_save_path = None
        try:
            if create_plots:
                plot_save_path = Path("./static") / create_plots_save_path
                plot_save_path.mkdir(parents = True, exist_ok = True)
                if llm_method != "azure_gpt_o1":
                    chain_plot = ChatPromptTemplate.from_template(plot_generation_prompt) | llm
                    out_plot = chain_plot.invoke({"dfs" : dfs, "path" : str(plot_save_path)}).content
                    if out_plot.startswith("```"):
                        out_plot = "\n".join(out_plot.split("\n")[1 : -1])
                else:
                    chain_plot = ChatPromptTemplate.from_template(plot_generation_prompt) | llm
                    out_plot = chain_plot.invoke({"dfs" : dfs, "path" : str(plot_save_path)}).content
                    code_extraction_chain = ChatPromptTemplate.from_template(code_extraction_prompt) | llm_4o.with_structured_output(Code)
                    out_plot = code_extraction_chain.invoke({"text" : out_plot}).code

                if verbose:
                    print("Plot code")
                    print(out_plot)
                    print("\n\n")

                exec(out_plot, globals(), namespace)
        except Exception as e:
            try:
                plot_message = f"Unable to fetch plots due to issue : {e}. Retrying Again."
                if verbose:
                    print(plot_message)
                chain_plot_try = ChatPromptTemplate.from_template(try_again_plot) | llm
                out_plot_again = chain_plot_try.invoke({"dfs" : dfs, "code" : out_plot, "error" : e}).content
                if out_plot_again.startswith("```"):
                    out_plot_again = "\n".join(out_plot_again.split("\n")[1 : -1])

                if verbose:
                    print("Retry Plot code")
                    print(out_plot_again)
                    print("\n\n")

                exec(out_plot_again, globals(), namespace)

            except Exception as e:
                plot_again_message = f"Unable to fetch plots due to issue : {e}. Returning empty plots."
                if verbose:
                    print(plot_again_message)
    
    meta_info = {
            "prompt_tokens": cb.prompt_tokens,
            "completion_tokens": cb.completion_tokens,
            "total_tokens": cb.total_tokens,
            "total_cost": cb.total_cost,
        }            
        
    return {
            "success": True,
            "message": str(plot_save_path),
            "metainfo": meta_info
        }