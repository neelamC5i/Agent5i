import asyncio
import re
from typing import List, Dict, Optional
from urllib.parse import urljoin, urlparse
import ast

import aiohttp
from bs4 import BeautifulSoup
from langchain_core.tools import BaseTool
from retry import retry

from hub.core.toolkit.tools.PdfWithImagesReaderTool import PdfWithImagesReaderTool

class WebsiteCrawlerTool(BaseTool):
    name: str = "WebsiteCrawler"
    description: str = """
    A tool for crawling websites and extracting content from multiple pages.
    input:
      - urls: A list of URLs (or a single URL string) to crawl
      - depth: How deep to follow links (default 1). Use depth=2 to follow sub-links.
      - limit: Max sub-links to follow per page (default 20)
      - url_filter: Optional substring or regex pattern. When depth>1, only follow links whose URL contains this pattern (e.g. "/about-us/media/" to stay within the media section)
    output: A dictionary with URLs as keys and their extracted plain-text content as values
    """
    
    async def fetch_page_content_async(self, url: str, headers: Optional[Dict] = None, timeout: int = 30, verbose: bool = False):
        """Fetch content from a URL, handling HTML and PDF formats."""
        try:
            if headers is None:
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
                }
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=headers, timeout=timeout) as res:
                    if verbose:
                        print(f"{res.headers.get('Content-Type', 'No Content Type received')}, url: {url}")
                    if res.status != 200:
                        if verbose:
                            print(f"Error, received status: {res.status} for url: {url}")
                        return None
                    if "text/html" in res.headers.get("Content-Type", ""):
                        content = await res.text()
                        soup = BeautifulSoup(content, "html.parser")
                        return {"type": "html", "data": soup}
                    elif "application/pdf" in res.headers.get("Content-Type", ""):
                        metadata = {
                            "pdf_url": url,
                            "verbose": verbose,
                            "output_dir": str(url).split("/")[-1] + "_pdf"
                        }
                        pdf_out = PdfWithImagesReaderTool(metadata)
                        return {"type": "pdf", "data": pdf_out["messages"]}
                    else:
                        if verbose:
                            print(f"HTML and PDF not found Issue for url: {url}")
                        return None
                    
        except Exception as e:
            print(f"Error faced {e} for url: {url}")
            return None
    
    def extract_links(self, soup: BeautifulSoup, base_url: str, verbose: bool = False):
        """Extract links from a BeautifulSoup object."""
        pg_urls = set()
        for pg_url in soup.find_all("a", href=True):
            abs_url = urljoin(base_url, pg_url["href"])
            pg_urls.add(abs_url)
        pg_urls = list(pg_urls)

        if verbose:    
            print("\n\n")
            print("#" * 100)
            for url in pg_urls:
                if "pdf" in str(url).lower():
                    print(f"PDF: {url}")
                print(url)
            print("#" * 100)
        
        return pg_urls
    
    async def url_reader_tool_async(self, url: str, depth: int = 2, headers: Optional[Dict] = None, 
                                  visited=None, verbose: bool = False, limit: int = 20, timeout=30,
                                  url_filter: Optional[str] = None):
        """Recursively read content from URLs up to the specified depth."""
        if verbose:
            print(f"depth: {depth}, url: {url}")
        
        if (depth == 0) or ((visited is not None) and (url in visited)):
            return {}

        if visited is None:
            visited = set()
        
        visited.add(url)

        out = await self.fetch_page_content_async(url, headers, timeout=timeout, verbose=verbose)
        if out == None:
            return {}
        
        if out["type"] == "pdf":
            pdf_data = out["data"]
            return {url: pdf_data}

        if out["type"] == "html":
            soup = out["data"]

        if soup is None:
            return {}

        # Rewrite anchor tags so their href is preserved in the plain-text output.
        # e.g. <a href="/about-us/media/post-1">Read Post</a>
        # becomes: "Read Post [https://fractal.ai/about-us/media/post-1]"
        for a_tag in soup.find_all("a", href=True):
            href = urljoin(url, a_tag["href"])
            link_text = a_tag.get_text(strip=True)
            a_tag.replace_with(f"{link_text} [{href}]")

        text = soup.get_text(separator="\n").strip()
        text = "\n".join([line.strip() for line in text.splitlines() if line.strip()])

        if depth == 1:
            return {url: text}
            
        data = {url: text}
        
        links = self.extract_links(soup, url, verbose)
        if verbose:
            print(f"For url: {url}, Extracted Links: {len(links)}")

        # Apply url_filter: only follow links whose URL matches the pattern
        if url_filter:
            links = [l for l in links if re.search(url_filter, l)]
            if verbose:
                print(f"After url_filter '{url_filter}': {len(links)} links remain")
        
        tasks = []
        if limit != -1:
            links = links[:limit]
        
        for link in links:
            tasks.append(self.url_reader_tool_async(
                url=link, depth=depth-1, visited=visited, 
                verbose=verbose, limit=limit, timeout=timeout,
                url_filter=url_filter
            ))
        
        results = await asyncio.gather(*tasks)
        for result in results:
            data.update(result)
        
        return data
    
    async def web_crawl(self, urls: List[str], depth: int = 1, limit: int = 20, 
                       timeout: int = 30, verbose: bool = False,
                       url_filter: Optional[str] = None):
        """Crawl multiple URLs and gather their content."""
        if not urls:
            return "No URLs provided."
        
        tasks = [self.url_reader_tool_async(
            url=url, depth=depth, limit=limit, timeout=timeout, verbose=verbose,
            url_filter=url_filter
        ) for url in urls]
        
        results = await asyncio.gather(*tasks)

        combined_data = {}
        for result in results:
            combined_data.update(result)

        return combined_data
    
    def _normalize_url(self, url: str) -> str:
        """Normalize a URL by adding scheme if missing."""
        url = url.strip()
        if not url:
            return url
        # If no scheme is present, prepend https://
        parsed = urlparse(url)
        if not parsed.scheme:
            url = "https://" + url
        return url

    def _parse_urls(self, urls: str):
        """Parse URLs from string input and normalize them."""
        if isinstance(urls, str):
            if urls.startswith("[") and urls.endswith("]"):
                url_list = ast.literal_eval(urls)
            else:
                url_list = [urls]  # Single URL
        else:
            url_list = urls
        # Normalize all URLs
        return [self._normalize_url(u) for u in url_list if u]

    @retry(tries=3, delay=1, backoff=2)
    def _run(self, urls: str, depth: int = 1, limit: int = 20, verbose: bool = False,
             url_filter: Optional[str] = None):
        """Run the crawling process for the provided URLs."""
        try:
            urls = self._parse_urls(urls)
            depth = int(depth)
            limit = int(limit)
            timeout = 30
            
            # Check if there's already a running event loop
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            
            if loop and loop.is_running():
                # We're inside a running event loop, create a new thread to run the coroutine
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(
                        asyncio.run,
                        self.web_crawl(
                            urls=urls, depth=depth, limit=limit,
                            timeout=timeout, verbose=verbose,
                            url_filter=url_filter
                        )
                    )
                    result = future.result()
            else:
                result = asyncio.run(self.web_crawl(
                    urls=urls, depth=depth, limit=limit, 
                    timeout=timeout, verbose=verbose,
                    url_filter=url_filter
                ))
            
            return result
        except Exception as e:
            return f"Error crawling websites: {e}"
    
    async def _arun(self, urls: str, depth: int = 1, limit: int = 20, verbose: bool = False,
                   url_filter: Optional[str] = None):
        """Use the tool asynchronously."""
        try:
            urls = self._parse_urls(urls)
            depth = int(depth)
            limit = int(limit)
            timeout = 30
            
            result = await self.web_crawl(
                urls=urls, depth=depth, limit=limit,
                timeout=timeout, verbose=verbose,
                url_filter=url_filter
            )
            return result
        except Exception as e:
            return f"Error crawling websites: {e}"
