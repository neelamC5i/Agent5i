# web_scraping_server.py
from typing import Dict, Any, List, Optional, Set
import asyncio
import aiohttp
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv()

mcp = FastMCP("Web Scraping")

async def fetch_page_content_async(
    url: str,
    headers: Optional[Dict] = None,
    timeout: int = 30
) -> Optional[Dict[str, Any]]:
    """
    Fetch content from a URL, handling HTML and PDF formats.
    
    Returns:
        dict with 'type' ('html' or 'pdf') and 'data', or None on error
    """
    try:
        if headers is None:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as res:
                if res.status != 200:
                    return None
                
                content_type = res.headers.get("Content-Type", "")
                
                if "text/html" in content_type:
                    content = await res.text()
                    soup = BeautifulSoup(content, "html.parser")
                    return {"type": "html", "data": soup, "url": url}
                elif "application/pdf" in content_type:
                    # For PDF, we'll return a note that PDF handling requires additional setup
                    return {"type": "pdf", "data": f"PDF detected at {url}", "url": url}
                else:
                    return None
    except Exception as e:
        return None

def extract_links(soup: BeautifulSoup, base_url: str) -> List[str]:
    """Extract all links from a BeautifulSoup object."""
    links = set()
    for link in soup.find_all("a", href=True):
        abs_url = urljoin(base_url, link["href"])
        links.add(abs_url)
    return list(links)

def extract_images(soup: BeautifulSoup, base_url: str) -> List[Dict[str, str]]:
    """Extract all image URLs from a BeautifulSoup object."""
    images = []
    for img in soup.find_all("img", src=True):
        img_url = urljoin(base_url, img["src"])
        images.append({
            "url": img_url,
            "alt": img.get("alt", ""),
            "title": img.get("title", "")
        })
    return images

async def url_reader_tool_async(
    url: str,
    depth: int = 1,
    headers: Optional[Dict] = None,
    visited: Optional[Set[str]] = None,
    limit: int = 20,
    timeout: int = 30
) -> Dict[str, str]:
    """
    Recursively read content from URLs up to the specified depth.
    
    Returns:
        dict mapping URLs to their extracted text content
    """
    if visited is None:
        visited = set()
    
    if depth == 0 or url in visited:
        return {}
    
    visited.add(url)
    
    out = await fetch_page_content_async(url, headers, timeout)
    if out is None:
        return {}
    
    if out["type"] == "pdf":
        return {url: out["data"]}
    
    if out["type"] == "html":
        soup = out["data"]
        text = soup.get_text(separator="\n").strip()
        text = "\n".join([line.strip() for line in text.splitlines() if line.strip()])
        
        if depth == 1:
            return {url: text}
        
        data = {url: text}
        
        # Extract links and crawl them
        links = extract_links(soup, url)
        if limit != -1:
            links = links[:limit]
        
        tasks = []
        for link in links:
            tasks.append(url_reader_tool_async(
                url=link,
                depth=depth - 1,
                headers=headers,
                visited=visited,
                limit=limit,
                timeout=timeout
            ))
        
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, dict):
                    data.update(result)
        
        return data
    
    return {}

@mcp.tool()
async def crawl_url(
    url: str,
    depth: int = 1,
    limit: int = 20,
    timeout: int = 30
) -> Dict[str, Any]:
    """
    Crawl a single URL with specified depth and limit.
    
    Args:
        url (str): URL to crawl
        depth (int): Depth of crawling (default: 1)
        limit (int): Maximum number of links to follow (default: 20, -1 for unlimited)
        timeout (int): Request timeout in seconds (default: 30)
    
    Returns:
        dict: Dictionary mapping URLs to their extracted content
    """
    try:
        result = await url_reader_tool_async(url, depth=depth, limit=limit, timeout=timeout)
        
        return {
            "success": True,
            "data": result,
            "url_count": len(result)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def crawl_urls(
    urls: List[str],
    depth: int = 1,
    limit: int = 20,
    timeout: int = 30
) -> Dict[str, Any]:
    """
    Crawl multiple URLs and gather their content.
    
    Args:
        urls (List[str]): List of URLs to crawl
        depth (int): Depth of crawling (default: 1)
        limit (int): Maximum number of links to follow per URL (default: 20, -1 for unlimited)
        timeout (int): Request timeout in seconds (default: 30)
    
    Returns:
        dict: Combined dictionary mapping URLs to their extracted content
    """
    try:
        if not urls:
            return {
                "success": False,
                "error": "No URLs provided"
            }
        
        tasks = [
            url_reader_tool_async(url, depth=depth, limit=limit, timeout=timeout)
            for url in urls
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        combined_data = {}
        for result in results:
            if isinstance(result, dict):
                combined_data.update(result)
            elif isinstance(result, Exception):
                # Log exception but continue
                pass
        
        return {
            "success": True,
            "data": combined_data,
            "url_count": len(combined_data),
            "input_urls": len(urls)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def extract_text(
    url: str,
    timeout: int = 30
) -> Dict[str, Any]:
    """
    Extract text content from a URL.
    
    Args:
        url (str): URL to extract text from
        timeout (int): Request timeout in seconds (default: 30)
    
    Returns:
        dict: Extracted text content
    """
    try:
        out = await fetch_page_content_async(url, timeout=timeout)
        
        if out is None:
            return {
                "success": False,
                "error": f"Failed to fetch content from {url}"
            }
        
        if out["type"] == "html":
            soup = out["data"]
            text = soup.get_text(separator="\n").strip()
            text = "\n".join([line.strip() for line in text.splitlines() if line.strip()])
            
            return {
                "success": True,
                "url": url,
                "text": text,
                "character_count": len(text)
            }
        elif out["type"] == "pdf":
            return {
                "success": True,
                "url": url,
                "text": out["data"],
                "note": "PDF content extraction requires additional setup"
            }
        else:
            return {
                "success": False,
                "error": f"Unsupported content type from {url}"
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def extract_links_tool(
    url: str,
    timeout: int = 30
) -> Dict[str, Any]:
    """
    Extract all links from a page.
    
    Args:
        url (str): URL to extract links from
        timeout (int): Request timeout in seconds (default: 30)
    
    Returns:
        dict: List of extracted links
    """
    try:
        out = await fetch_page_content_async(url, timeout=timeout)
        
        if out is None or out["type"] != "html":
            return {
                "success": False,
                "error": f"Failed to fetch HTML content from {url}"
            }
        
        soup = out["data"]
        links = extract_links(soup, url)
        
        return {
            "success": True,
            "url": url,
            "links": links,
            "link_count": len(links)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def extract_images_tool(
    url: str,
    timeout: int = 30
) -> Dict[str, Any]:
    """
    Extract image URLs from a page.
    
    Args:
        url (str): URL to extract images from
        timeout (int): Request timeout in seconds (default: 30)
    
    Returns:
        dict: List of extracted image information
    """
    try:
        out = await fetch_page_content_async(url, timeout=timeout)
        
        if out is None or out["type"] != "html":
            return {
                "success": False,
                "error": f"Failed to fetch HTML content from {url}"
            }
        
        soup = out["data"]
        images = extract_images(soup, url)
        
        return {
            "success": True,
            "url": url,
            "images": images,
            "image_count": len(images)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def fetch_page_content(
    url: str,
    timeout: int = 30,
    headers: Optional[Dict] = None
) -> Dict[str, Any]:
    """
    Get raw page content (HTML or PDF detection).
    
    Args:
        url (str): URL to fetch
        timeout (int): Request timeout in seconds (default: 30)
        headers (Dict, optional): Custom HTTP headers
    
    Returns:
        dict: Raw page content information
    """
    try:
        out = await fetch_page_content_async(url, headers, timeout)
        
        if out is None:
            return {
                "success": False,
                "error": f"Failed to fetch content from {url}"
            }
        
        if out["type"] == "html":
            soup = out["data"]
            return {
                "success": True,
                "url": url,
                "type": "html",
                "title": soup.title.string if soup.title else None,
                "has_content": True
            }
        elif out["type"] == "pdf":
            return {
                "success": True,
                "url": url,
                "type": "pdf",
                "note": "PDF detected"
            }
        else:
            return {
                "success": False,
                "error": "Unknown content type"
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

if __name__ == "__main__":
    mcp.run(transport="stdio")
