# search_server.py
from typing import Dict, Any, Optional
import os
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from langchain_community.utilities import GoogleSerperAPIWrapper

# Load .env from project root (MCP may run as subprocess with different CWD)
_env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
load_dotenv(dotenv_path=_env_path)

mcp = FastMCP("Search")

# Set up Serper API key if available (from .env or existing env)
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")
if SERPER_API_KEY:
    os.environ["SERPER_API_KEY"] = SERPER_API_KEY

@mcp.tool()
async def google_search(
    query: str,
    num: int = 10,
    search_type: Optional[str] = None
) -> Dict[str, Any]:
    """
    Perform a Google search using the Serper API.

    Args:
        query: Search query string.
        num: Number of results to return (default: 10). Valid range 1–100.
        search_type: Type of search: "web" (default /search), "news" (/news), or "images" (/images). Uses the wrapper’s ``type`` for news/images.

    Returns:
        dict: On success: ``{"success": True, "query", "results": [...], "result_count"}``. Each result has
        ``title``, ``link``, and ``snippet`` (and ``date`` for news, ``imageUrl`` for images). On failure:
        ``{"success": False, "error": "..."}``.
    """
    try:
        if not SERPER_API_KEY:
            return {
                "success": False,
                "error": "SERPER_API_KEY not configured. Please set it in environment variables."
            }
        
        if search_type and search_type.lower() in ["news", "images"]:
            search = GoogleSerperAPIWrapper(type=search_type, k=num)
        else:
            search = GoogleSerperAPIWrapper(k=num)
        results = search.results(query)
        
        # Format results
        formatted_results = []
        if isinstance(results, dict):
            if "organic" in results:
                for item in results["organic"][:num]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "snippet": item.get("snippet", "")
                    })
            elif "news" in results:
                for item in results["news"][:num]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "snippet": item.get("snippet", ""),
                        "date": item.get("date", "")
                    })
            elif "images" in results:
                for item in results["images"][:num]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "imageUrl": item.get("imageUrl", "")
                    })
        
        return {
            "success": True,
            "query": query,
            "results": formatted_results,
            "result_count": len(formatted_results)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def search_with_sources(
    query: str,
    num: int = 10
) -> Dict[str, Any]:
    """
    Perform a Google search with source citations.

    Args:
        query: Search query string.
        num: Number of results to return (default: 10). Valid range 1–100.

    Returns:
        dict: On success: ``{"success": True, "query", "results": [...], "result_count"}``. Each result has
        ``title``, ``link``, ``snippet``, ``source``, and ``position``. On failure: ``{"success": False, "error": "..."}``.
    """
    try:
        if not SERPER_API_KEY:
            return {
                "success": False,
                "error": "SERPER_API_KEY not configured. Please set it in environment variables."
            }
        
        search = GoogleSerperAPIWrapper(k=num)
        results = search.results(query)
        
        formatted_results = []
        if isinstance(results, dict) and "organic" in results:
            for item in results["organic"][:num]:
                formatted_results.append({
                    "title": item.get("title", ""),
                    "link": item.get("link", ""),
                    "snippet": item.get("snippet", ""),
                    "source": item.get("source", ""),
                    "position": item.get("position", 0)
                })
        
        return {
            "success": True,
            "query": query,
            "results": formatted_results,
            "result_count": len(formatted_results)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def search_news(
    query: str,
    num: int = 10
) -> Dict[str, Any]:
    """
    Search for news articles via the Serper API.

    Args:
        query: Search query string.
        num: Number of results to return (default: 10). Valid range 1–100.

    Returns:
        dict: On success: ``{"success": True, "query", "results": [...], "result_count"}``. Each result has
        ``title``, ``link``, ``snippet``, ``date``, and ``source`` (or organic fallback without ``date``/``source``).
        On failure: ``{"success": False, "error": "..."}``.
    """
    try:
        if not SERPER_API_KEY:
            return {
                "success": False,
                "error": "SERPER_API_KEY not configured. Please set it in environment variables."
            }
        
        search = GoogleSerperAPIWrapper(type="news", k=num)
        results = search.results(query)
        
        formatted_results = []
        if isinstance(results, dict):
            if "news" in results:
                for item in results["news"][:num]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "snippet": item.get("snippet", ""),
                        "date": item.get("date", ""),
                        "source": item.get("source", "")
                    })
            elif "organic" in results:
                # Fallback to organic results if news not available
                for item in results["organic"][:num]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "snippet": item.get("snippet", "")
                    })
        
        return {
            "success": True,
            "query": query,
            "results": formatted_results,
            "result_count": len(formatted_results)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def search_images(
    query: str,
    num: int = 10
) -> Dict[str, Any]:
    """
    Search for images via the Serper API.

    Args:
        query: Search query string.
        num: Number of results to return (default: 10). Valid range 1–100.

    Returns:
        dict: On success: ``{"success": True, "query", "results": [...], "result_count"}``. Each result has
        ``title``, ``link``, ``imageUrl``, and ``source`` (or organic fallback with ``snippet``). On failure:
        ``{"success": False, "error": "..."}``.
    """
    try:
        if not SERPER_API_KEY:
            return {
                "success": False,
                "error": "SERPER_API_KEY not configured. Please set it in environment variables."
            }
        
        search = GoogleSerperAPIWrapper(type="images", k=num)
        results = search.results(query)
        
        formatted_results = []
        if isinstance(results, dict):
            if "images" in results:
                for item in results["images"][:num]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "imageUrl": item.get("imageUrl", ""),
                        "source": item.get("source", "")
                    })
            elif "organic" in results:
                # Fallback to organic results if images not available
                for item in results["organic"][:num]:
                    formatted_results.append({
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "snippet": item.get("snippet", "")
                    })
        
        return {
            "success": True,
            "query": query,
            "results": formatted_results,
            "result_count": len(formatted_results)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

if __name__ == "__main__":
    mcp.run(transport="stdio")
