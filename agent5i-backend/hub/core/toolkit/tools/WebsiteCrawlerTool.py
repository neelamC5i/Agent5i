import aiohttp
import asyncio
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from typing import Optional, Set, Literal, Dict
from langchain.pydantic_v1 import BaseModel, Field
from langchain.prompts import ChatPromptTemplate
from hub.core.toolkit.tools.PdfWithImagesReaderTool import PdfWithImagesReaderTool
from hub.core.llm.base import get_llm_instance
from hub.config import LLM_CONFIG
import ast

async def fetch_page_content_async(url : str, headers : Optional[Dict] = None, timeout : int = 30, llm = None, verbose = False):
    """
    url : str = url from which we want to fetch data.
    headers : Optional[Dict] = useful for requesting url as otherwise could be considered as bot creating issue.
    timeout : int = max time to wait for the response from the url 
    """
    try:
        if headers is None:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers = headers, timeout = timeout) as res:
                if verbose:
                    print(f"{res.headers.get('Content-Type', 'No Content Type recieved')}, url : {url}")
                if res.status != 200:
                    if verbose:
                        print(f"Error, recieved status : {res.status}  for url : {url}")
                    return None
                if "text/html" in res.headers.get("Content-Type", ""):
                    content = await res.text()
                    soup = BeautifulSoup(content, "html.parser")
                    return {"type" : "html", "data" : soup}
                elif "application/pdf" in res.headers.get("Content-Type", ""):
                    metadata = {
                        "pdf_url" : url,
                        "verbose" : verbose,
                        "output_dir" : str(url).split("/")[-1] + "_pdf"
                    }
                    pdf_out = PdfWithImagesReaderTool(metadata)
                    return {"type" : "pdf", "data" : pdf_out["messages"]}
                else:
                    if verbose:
                        print(f"HTML and PDF not found Issue for url : {url}")
                        print("\n\n")
                        print("#" * 100)
                        print(f"URL : {url} \nstatus : {res.status}\ncontent_type : {res.headers.get('Content-Type', '')}")
                        print("*" * 100)
                        print("\n\n")
                    return None
                
                
    except Exception as e:
        print(f"Error faced {e} for url : {url}")
        return None

def extract_links(soup : BeautifulSoup, base_url : str, verbose : bool = False):
    pg_urls = set()
    for pg_url in soup.find_all("a", href = True):
        abs_url = urljoin(base_url, pg_url["href"])
        pg_urls.add(abs_url)
    pg_urls = list(pg_urls)

    if verbose:    
        print("\n\n")
        print("#" * 100)
        for url in pg_urls:
            if "pdf" in str(url).lower():
                print(f"PDF : {url}")
            print(url)
        print("#" * 100)
    
    return pg_urls


async def url_reader_tool_async(url : str,
                                depth : int = 2,
                                headers : Optional[Dict] = None,
                                visited : Optional[Set[str]] = None,
                                verbose : bool = False,
                                limit : int = 20,
                                timeout = 30,
                                llm = None):
    if verbose:
        print(f"depth : {depth}, url : {url}")
    
    if (depth == 0) or ((visited is not None) and (url in visited)):
        return {}

    if visited is None:
        visited = set()
    
    visited.add(url)

    out = await fetch_page_content_async(url, headers, timeout = timeout, llm = llm, verbose = verbose)
    if out == None:
        return {}
    
    if out["type"] == "pdf":
        pdf_data = out["data"]
        return {url : pdf_data}

    if out["type"] == "html":
        soup = out["data"]

    if soup is None:
        return {}
    
    text = soup.get_text(separator = "\n").strip()
    text = "\n".join([line.strip() for line in text.splitlines() if line.strip()])

    if depth == 1:
        return {url : text}
    data = {url : text}
    
    links = extract_links(soup, url)
    if verbose:
        print(f"For url : {url}, Extracted Links : {len(links)}")
    
    tasks = []
    if limit != -1:
        links = links[: limit]
    
    for link in links:
        tasks.append(url_reader_tool_async(url = link, 
                                           depth = depth - 1, 
                                           visited = visited, 
                                           verbose = verbose, 
                                           limit = limit, 
                                           timeout = timeout))
    
    results = await asyncio.gather(*tasks)
    for result in results:
        data.update(result)
    
    return data


async def web_crawl(metadata : Dict, llm):
    if "urls" in metadata:
        urls = ast.literal_eval(metadata["urls"])
    else:
        urls = []
    if len(urls) == 0:
        return "No urls provided."
    
    depth = int(metadata.get("depth", 1))
    limit = int(metadata.get("limit", 20))
    timeout = int(metadata.get("timeout", 30))
    verbose = ast.literal_eval(metadata.get("verbose", "False"))


    tasks = [url_reader_tool_async(url = url, depth = depth, limit = limit, timeout = timeout, verbose = verbose, llm = llm) for url in urls]
    results = await asyncio.gather(*tasks)

    combined_data = {}
    for result in results:
        combined_data.update(result)

    return combined_data

def WebsiteCrawlerTool(metadata : Dict):
    model_name = metadata.get("model_name", "gemini-1.5-pro")
    temperature = metadata.get("temperature", 0.1)
    llm_method = metadata.get("LLM_METHOD", "gemini")
    LLM_CONFIG[llm_method]["model_name"] = model_name
    LLM_CONFIG[llm_method]["llm_kwargs"]["temperature"] = temperature
    llm = get_llm_instance(llm_method, **LLM_CONFIG[llm_method])

    output = asyncio.run(web_crawl(metadata, llm = llm))
    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
    }

    return {
        "success": True,
        "message": str(output),
        "metainfo": meta_info
    }