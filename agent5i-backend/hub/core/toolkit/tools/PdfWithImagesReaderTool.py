import asyncio
from typing import Dict, List, Optional, Union
from langchain_core.messages import HumanMessage
from langchain_openai.chat_models import AzureChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
import shutil
import fitz
import requests
import os
from io import BytesIO
import base64
from pathlib import Path
from langchain_community.callbacks.manager import get_openai_callback
from hub.core.prompt_hub.HLSCIBlobURLAgent import SYSTEM_PROMPT, summary_prompt
from hub.core.llm.base import get_llm_instance
from hub.config import LLM_CONFIG

from openai import RateLimitError
from google.api_core import exceptions

def encode_image(img_path : str):
    with open(img_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")

def create_images_from_pdf_url(pdf_url : str, 
                               output_dir : str = "temp_output_dir", 
                               verbose : bool = False) -> List[str]:

    pdf_name = str(pdf_url).split("/")[-1].split(".pdf")[0]
    if verbose:
        print(f"Pdf_name : {pdf_name}")
    
    pdf_data_resp = requests.get(pdf_url, stream = True, timeout = 30)
    if pdf_data_resp.status_code != 200:
        print(f"Failed to fetch PDF, status code: {pdf_data_resp.status_code}")
        return []

    pdf_stream = BytesIO(pdf_data_resp.content)
    pdf_doc = fitz.open(stream = pdf_stream, filetype = "pdf")
    paths = []

    

    for page_num in range(len(pdf_doc)):
        page = pdf_doc.load_page(page_num)
        pix = page.get_pixmap()
        output_path = os.path.join(output_dir, f"{pdf_name}_{page_num + 1}.png")
        if verbose:
            print(f"output_path : {output_path}")

        pix.save(output_path)
        paths.append(output_path)
        if verbose:
            print(f"For {pdf_name} saved page {page_num} to {output_path}")

    if verbose:
        print("All pages saved.")

    pdf_doc.close()
    return paths

def create_images_from_pdf(pdf_path : str, 
                           output_dir : str = "temp_output_dir", 
                           verbose : bool = False) -> List[str]:
    
    pdf_name = str(pdf_path).split("/")[-1].split(".pdf")[0]
    pdf_doc = fitz.open(pdf_path)
    paths = []

    for page_num in range(len(pdf_doc)):
        page = pdf_doc.load_page(page_num)
        pix = page.get_pixmap()
        output_path = os.path.join(output_dir, f"{pdf_name}_{page_num + 1}.png")
        pix.save(output_path)
        paths.append(output_path)

        if verbose:
            print(f"For {pdf_name} saved page {page_num} to {output_path}")

    if verbose:
        print("All pages saved.")

    pdf_doc.close()
    return paths

async def process_page(llm : Union[AzureChatOpenAI, ChatGoogleGenerativeAI],
                       semaphore : asyncio.Semaphore, 
                       img_path : Union[str, Path], 
                       prompt : str, 
                       verbose : bool):
    
    async with semaphore:
        img_encoded = encode_image(img_path)
        message = HumanMessage(
            content=[
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_encoded}"}},
            ]
        )
        try:
            result = await llm.ainvoke([message])
            if verbose:
                print(f"Processed page {img_path}. Result: {result.content}")
            return result.content
        except Exception as e:
            print(f"Error processing page {img_path}: {e}")
            return None

async def read_pdf_with_images(metadata: Dict = {},
                               llm : Optional[Union[AzureChatOpenAI, ChatGoogleGenerativeAI]] = None) -> Optional[Dict]:

    pdf_path = metadata.get("pdf_path")
    pdf_url = metadata.get("pdf_url")
    output_dir = str(os.path.abspath(metadata.get("output_dir", "temp_output_dir")))
    verbose = metadata.get("verbose", False)
    max_cons_calls = metadata.get("max_cons_calls", 4)  # Default to 2 concurrent calls
    semaphore = asyncio.Semaphore(max_cons_calls)

    try:
        if verbose:
            print(f"Deleting {output_dir} if already present.")
        shutil.rmtree(output_dir)
    except:
        pass
    os.makedirs(output_dir, exist_ok = True)

    if verbose:
        print(f"Created directory: {output_dir}")

    if pdf_path:
        img_paths = create_images_from_pdf(pdf_path=pdf_path, output_dir=output_dir, verbose=verbose)
    elif pdf_url:
        img_paths = create_images_from_pdf_url(pdf_url=pdf_url, output_dir=output_dir, verbose=verbose)
    else:
        raise ValueError("No PDF provided. Provide a pdf_path or pdf_url.")

    with get_openai_callback() as cb:
        try:
            output_tasks = [
                process_page(llm, semaphore, img_path, SYSTEM_PROMPT, verbose) for img_path in img_paths
            ]
            summary_tasks = [
                process_page(llm, semaphore, img_path, summary_prompt, verbose) for img_path in img_paths
            ]

            outputs = await asyncio.gather(*output_tasks)
            summaries = await asyncio.gather(*summary_tasks)

            shutil.rmtree(Path(output_dir))

            if verbose:
                print(f"Callback info: {cb}")

            return {
                "outputs" : outputs,
                "summaries" : summaries,
                "cb" : cb
            }
        except (RateLimitError, exceptions.ResourceExhausted) as e:
            raise e

def PdfWithImagesReaderTool(metadata : dict = {}):
    llm = get_llm_instance(llm_method = "gemini", **LLM_CONFIG["gemini"])
    out_dct = asyncio.run(read_pdf_with_images(metadata = metadata, llm = llm))

    cb = out_dct["cb"]
    outputs = out_dct["outputs"]
    summaries = out_dct["summaries"]

    prompt_tokens = cb.prompt_tokens
    completion_tokens = cb.completion_tokens
    total_tokens = cb.total_tokens
    total_cost = cb.total_cost
    

    return {
        "success": True,
        "message": str({"outputs": outputs, "summaries": summaries}),
        "metainfo": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "total_cost": total_cost,
        },
    }