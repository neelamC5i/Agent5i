# apify_scraper_server.py
from typing import Dict, Any, List, Optional
import os
import json
import httpx
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv()

mcp = FastMCP("Apify Social Media Scraper")

APIFY_API_KEY = os.getenv("APIFY_TOKEN")
APIFY_BASE_URL = "https://api.apify.com/v2"

# ─────────────────────────────────────────────
# Actor IDs  (format: creator~actor-name)
#
# LinkedIn  — all from harvestapi, all no-cookies required
# Instagram — official apify~ actors (stable, no login)
# YouTube   — streamers~youtube-scraper (most popular, no API key)
# ─────────────────────────────────────────────
ACTORS = {
    # ── LinkedIn (harvestapi suite — explicitly no cookies) ──────────────
    "linkedin_profile":          "harvestapi~linkedin-profile-scraper",         # Profile details by URL
    "linkedin_profile_search":   "harvestapi~linkedin-profile-search",          # Search people by keyword/filter
    "linkedin_profile_by_name":  "harvestapi~linkedin-profile-search-by-name",  # Find profiles by full name
    "linkedin_company":          "harvestapi~linkedin-company",                  # Company page details
    "linkedin_company_employees":"harvestapi~linkedin-company-employees",       # Employees of a company
    "linkedin_profile_posts":    "harvestapi~linkedin-profile-posts",           # Posts from a profile
    "linkedin_post_search":      "harvestapi~linkedin-post-search",             # Search posts by keyword
    "linkedin_jobs":             "harvestapi~linkedin-job-search",              # Job listings (no login)

    # ── Instagram (official apify~ actors — no login required) ───────────
    "instagram_profile":         "apify~instagram-profile-scraper",
    "instagram_posts":           "apify~instagram-post-scraper",
    "instagram_hashtag":         "apify~instagram-hashtag-scraper",
    "instagram_comments":        "apify~instagram-comment-scraper",
    "instagram_scraper":         "apify~instagram-scraper",                     # General purpose

    # ── YouTube (streamers~youtube-scraper — most popular, no API key) ───
    # One actor covers search, channels, videos, and playlists.
    # Comments use a dedicated companion actor.
    "youtube_scraper":           "streamers~youtube-scraper",
    "youtube_comments":          "streamers~youtube-comments-scraper",
}


# ─────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────

def _run_actor_sync(
    actor_id: str,
    run_input: Dict[str, Any],
    timeout_secs: int = 120,
    memory_mb: int = 256,
) -> Dict[str, Any]:
    """
    Run an Apify actor synchronously and return its dataset items.
    Blocks until the run finishes (or times out).
    """
    if not APIFY_API_KEY:
        return {"success": False, "error": "APIFY_API_KEY is not set in environment variables."}

    url = f"{APIFY_BASE_URL}/acts/{actor_id}/run-sync-get-dataset-items"
    params = {
        "token": APIFY_API_KEY,
        "timeout": timeout_secs,
        "memory": memory_mb,
    }

    try:
        with httpx.Client(timeout=timeout_secs + 30) as client:
            response = client.post(url, json=run_input, params=params)

        if response.status_code == 200:
            items = response.json()
            return {"success": True, "data": items, "count": len(items)}
        else:
            return {
                "success": False,
                "error": f"Actor run failed — HTTP {response.status_code}: {response.text}",
            }
    except httpx.TimeoutException:
        return {"success": False, "error": f"Actor run timed out after {timeout_secs}s."}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _run_actor_async(actor_id: str, run_input: Dict[str, Any], memory_mb: int = 256) -> Dict[str, Any]:
    """
    Kick off an actor run asynchronously and return the run ID.
    Poll status with get_run_status(), then fetch data with get_run_results().
    """
    if not APIFY_API_KEY:
        return {"success": False, "error": "APIFY_API_KEY is not set in environment variables."}

    url = f"{APIFY_BASE_URL}/acts/{actor_id}/runs"
    params = {"token": APIFY_API_KEY, "memory": memory_mb}

    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(url, json=run_input, params=params)

        if response.status_code in (200, 201):
            data = response.json().get("data", {})
            return {
                "success": True,
                "run_id": data.get("id"),
                "status": data.get("status"),
                "dataset_id": data.get("defaultDatasetId"),
            }
        return {
            "success": False,
            "error": f"Failed to start actor — HTTP {response.status_code}: {response.text}",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# ─────────────────────────────────────────────
# Utility tools
# ─────────────────────────────────────────────

@mcp.tool()
async def get_run_status(run_id: str) -> Dict[str, Any]:
    """
    Check the status of an async Apify actor run.

    Args:
        run_id (str): The run ID returned by an async scrape call.

    Returns:
        dict: run status, dataset_id, started_at, finished_at.
    """
    try:
        url = f"{APIFY_BASE_URL}/actor-runs/{run_id}"
        headers = {"Authorization": f"Bearer {APIFY_API_KEY}"}
        with httpx.Client(timeout=15) as client:
            response = client.get(url, headers=headers)
        if response.status_code == 200:
            data = response.json().get("data", {})
            return {
                "success": True,
                "run_id": run_id,
                "status": data.get("status"),
                "dataset_id": data.get("defaultDatasetId"),
                "started_at": data.get("startedAt"),
                "finished_at": data.get("finishedAt"),
            }
        return {"success": False, "error": f"HTTP {response.status_code}: {response.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
async def get_run_results(dataset_id: str, limit: int = 100) -> Dict[str, Any]:
    """
    Fetch results from a completed Apify dataset (from an async run).

    Args:
        dataset_id (str): The dataset ID from get_run_status.
        limit (int): Max number of items to return (default: 100).

    Returns:
        dict: Dataset items.
    """
    try:
        url = f"{APIFY_BASE_URL}/datasets/{dataset_id}/items"
        params = {"token": APIFY_API_KEY, "limit": limit, "format": "json"}
        with httpx.Client(timeout=30) as client:
            response = client.get(url, params=params)
        if response.status_code == 200:
            items = response.json()
            return {"success": True, "data": items, "count": len(items)}
        return {"success": False, "error": f"HTTP {response.status_code}: {response.text}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ─────────────────────────────────────────────
# LinkedIn tools  (harvestapi — no cookies)
# ─────────────────────────────────────────────

@mcp.tool()
async def scrape_linkedin_profiles(
    profile_urls: List[str],
    max_results: int = 10,
) -> Dict[str, Any]:
    """
    Scrape LinkedIn public profile details by profile URL. No cookies required.
    Extracts: name, headline, location, current company, experience, education, skills.

    Actor: harvestapi/linkedin-profile-scraper

    Args:
        profile_urls (List[str]): LinkedIn profile URLs.
            e.g. ["https://www.linkedin.com/in/satyanadella/"]
        max_results (int): Max profiles to return (default: 10).

    Returns:
        dict: Structured profile data.
    """
    run_input = {
        "profileScraperMode": "Profile details no email ($4 per 1k)",
        "queries": profile_urls,
    }
    return _run_actor_sync(ACTORS["linkedin_profile"], run_input)


@mcp.tool()
async def search_linkedin_profiles(
    keywords: str,
    location: Optional[str] = None,
    max_results: int = 25,
    scrape_mode: str = "short",
) -> Dict[str, Any]:
    """
    Search LinkedIn people profiles by keyword and optional location. No cookies required.

    Actor: harvestapi/linkedin-profile-search

    Args:
        keywords (str): Search query, e.g. "data scientist python".
        location (str, optional): Filter by location, e.g. "India".
        max_results (int): Max profiles (default: 25; one search page = 25 results).
        scrape_mode (str): "Short" (basic info, cheaper) or "Full" (complete profile).
            Default: "Short"

    Returns:
        dict: Matching LinkedIn profiles.
    """
    mode_map = {"short": "Short", "full": "Full"}
    run_input = {
        "searchQuery": keywords,
        "maxItems": max_results,
        "profileScraperMode": mode_map.get(scrape_mode.lower(), scrape_mode),
    }
    if location:
        run_input["locations"] = [location]
    return _run_actor_sync(ACTORS["linkedin_profile_search"], run_input)


@mcp.tool()
async def find_linkedin_profiles_by_name(
    first_name: str,
    last_name: str,
    max_results: int = 5,
) -> Dict[str, Any]:
    """
    Find LinkedIn profile URLs by first and last name. No cookies required.
    Useful for locating a specific person's profile before scraping full details.

    Actor: harvestapi/linkedin-profile-search-by-name

    Args:
        first_name (str): First name of the person, e.g. "Sundar".
        last_name (str): Last name of the person, e.g. "Pichai".
        max_results (int): Max results (default: 5).

    Returns:
        dict: Profile URLs and basic info.
    """
    run_input = {
        "profileScraperMode": "Short",
        "firstName": first_name,
        "lastName": last_name,
        "maxItems": max_results,
    }
    return _run_actor_sync(ACTORS["linkedin_profile_by_name"], run_input)


@mcp.tool()
async def scrape_linkedin_company(
    company_urls: List[str],
    max_results: int = 10,
) -> Dict[str, Any]:
    """
    Scrape LinkedIn company page details. No cookies required.
    Extracts: name, industry, employee count, website, description, specialties, HQ location.

    Actor: harvestapi/linkedin-company-scraper

    Args:
        company_urls (List[str]): LinkedIn company page URLs.
            e.g. ["https://www.linkedin.com/company/microsoft/"]
        max_results (int): Max companies (default: 10).

    Returns:
        dict: Company details.
    """
    run_input = {
        "companies": company_urls,
    }
    return _run_actor_sync(ACTORS["linkedin_company"], run_input)


@mcp.tool()
async def scrape_linkedin_company_employees(
    company_urls: List[str],
    max_employees: int = 50,
    scrape_mode: str = "short",
) -> Dict[str, Any]:
    """
    Scrape employee list from LinkedIn company pages. No cookies required.
    Extracts: name, title, location, profile URL (full profile if mode='full').

    Actor: harvestapi/linkedin-company-employees

    Args:
        company_urls (List[str]): LinkedIn company page URLs.
            e.g. ["https://www.linkedin.com/company/google/"]
        max_employees (int): Max employees per company (default: 50).
        scrape_mode (str): "short" (name, title, URL) or "full" (complete profile).
            Default: "short"

    Returns:
        dict: Employee profiles.
    """
    mode_map = {
        "short": "Short ($4 per 1k)",
        "full": "Full ($8 per 1k)",
    }
    run_input = {
        "companies": company_urls,
        "maxItems": max_employees,
        "profileScraperMode": mode_map.get(scrape_mode.lower(), scrape_mode),
    }
    return _run_actor_sync(ACTORS["linkedin_company_employees"], run_input)


@mcp.tool()
async def scrape_linkedin_profile_posts(
    profile_urls: List[str],
    max_posts: int = 20,
    scrape_reactions: bool = False,
    scrape_comments: bool = False,
) -> Dict[str, Any]:
    """
    Scrape posts from LinkedIn profiles. No cookies required.
    Extracts: post content, media attachments, reactions count, comments count, timestamp.

    Actor: harvestapi/linkedin-profile-posts

    Args:
        profile_urls (List[str]): LinkedIn profile URLs.
            e.g. ["https://www.linkedin.com/in/satyanadella/"]
        max_posts (int): Max posts per profile (default: 20).
        scrape_reactions (bool): Also fetch per-post reactions (default: False).
        scrape_comments (bool): Also fetch per-post comments (default: False).

    Returns:
        dict: Post data.
    """
    run_input = {
        "targetUrls": profile_urls,
        "maxPosts": max_posts,
        "scrapeReactions": scrape_reactions,
        "scrapeComments": scrape_comments,
    }
    return _run_actor_sync(ACTORS["linkedin_profile_posts"], run_input)


@mcp.tool()
async def search_linkedin_posts(
    keywords: str,
    max_posts: int = 20,
    sort_by: str = "relevance",
) -> Dict[str, Any]:
    """
    Search LinkedIn posts by keyword. No cookies required.
    Extracts: post content, author, reactions count, comments count, media, timestamp.

    Actor: harvestapi/linkedin-post-search

    Args:
        keywords (str): Search keyword or phrase, e.g. "generative AI trends".
        max_posts (int): Max posts to return (default: 20).
        sort_by (str): "relevance" (default) or "date" (newest first).

    Returns:
        dict: Matching posts.
    """
    run_input = {
        "searchQueries": [keywords],
        "maxPosts": max_posts,
        "sortBy": sort_by,
    }
    return _run_actor_sync(ACTORS["linkedin_post_search"], run_input)


@mcp.tool()
async def scrape_linkedin_jobs(
    keywords: str,
    location: Optional[str] = None,
    max_jobs: int = 25,
) -> Dict[str, Any]:
    """
    Search and scrape LinkedIn job listings. No login or cookies required.
    Extracts: job title, company, location, salary (if listed), full description, posted date.

    Actor: harvestapi/linkedin-job-search

    Args:
        keywords (str): Job title or keywords, e.g. "machine learning engineer".
        location (str, optional): Job location, e.g. "Bangalore, India".
        max_jobs (int): Max jobs to return (default: 25).

    Returns:
        dict: Job listings.
    """
    run_input = {
        "jobTitles": [keywords],
        "maxItems": max_jobs,
    }
    if location:
        run_input["locations"] = [location]
    return _run_actor_sync(ACTORS["linkedin_jobs"], run_input)


# ─────────────────────────────────────────────
# Instagram tools  (official apify~ — no login)
# ─────────────────────────────────────────────

@mcp.tool()
async def scrape_instagram_profile(
    usernames: List[str],
) -> Dict[str, Any]:
    """
    Scrape public Instagram profile info. No login required.
    Extracts: username, full name, bio, followers, following, post count,
    verification status, website, contact email (if listed in bio).

    Actor: apify/instagram-profile-scraper

    Args:
        usernames (List[str]): Instagram usernames without @.
            e.g. ["nike", "natgeo"]

    Returns:
        dict: Profile data.
    """
    return _run_actor_sync(ACTORS["instagram_profile"], {"usernames": usernames})


@mcp.tool()
async def scrape_instagram_posts(
    usernames: List[str],
    max_posts: int = 20,
) -> Dict[str, Any]:
    """
    Scrape posts from public Instagram profiles.
    Extracts: caption, likes, comments count, timestamp, media URLs, hashtags, mentions.

    Actor: apify/instagram-post-scraper

    Args:
        usernames (List[str]): Instagram usernames without @.
            e.g. ["nike", "natgeo"]
        max_posts (int): Max posts per account (default: 20).

    Returns:
        dict: Post data.
    """
    run_input = {
        "username": usernames,
        "resultsLimit": max_posts,
    }
    return _run_actor_sync(ACTORS["instagram_posts"], run_input)


@mcp.tool()
async def scrape_instagram_hashtag(
    hashtags: List[str],
    max_posts: int = 30,
) -> Dict[str, Any]:
    """
    Scrape Instagram posts by hashtag.
    Extracts: caption, likes, comments count, timestamp, media URLs, location, author.

    Actor: apify/instagram-hashtag-scraper

    Args:
        hashtags (List[str]): Hashtags without #, e.g. ["travel", "food"].
        max_posts (int): Max posts per hashtag (default: 30).

    Returns:
        dict: Posts for each hashtag.
    """
    run_input = {
        "hashtags": hashtags,
        "resultsLimit": max_posts,
    }
    return _run_actor_sync(ACTORS["instagram_hashtag"], run_input)


@mcp.tool()
async def scrape_instagram_comments(
    post_urls: List[str],
    max_comments: int = 50,
) -> Dict[str, Any]:
    """
    Scrape comments from Instagram posts or reels.
    Extracts: comment text, username, timestamp, likes on comment, replies.

    Actor: apify/instagram-comment-scraper

    Args:
        post_urls (List[str]): Instagram post or reel URLs.
            e.g. ["https://www.instagram.com/p/ABC123/"]
        max_comments (int): Max comments per post (default: 50).

    Returns:
        dict: Comment data.
    """
    run_input = {
        "directUrls": post_urls,
        "resultsLimit": max_comments,
    }
    return _run_actor_sync(ACTORS["instagram_comments"], run_input)


@mcp.tool()
async def scrape_instagram_general(
    urls_or_queries: List[str],
    scrape_type: str = "posts",
    max_results: int = 20,
) -> Dict[str, Any]:
    """
    General-purpose Instagram scraper. Accepts a mix of profile URLs, hashtags, or keywords.

    Actor: apify/instagram-scraper

    Args:
        urls_or_queries (List[str]): Instagram URLs or search queries.
            e.g. ["https://www.instagram.com/nike/", "#travel", "New York"]
        scrape_type (str): "posts", "profiles", "comments", or "details". Default: "posts"
        max_results (int): Max results (default: 20).

    Returns:
        dict: Scraped data.
    """
    run_input = {
        "directUrls": [u for u in urls_or_queries if u.startswith("http")],
        "search": [u for u in urls_or_queries if not u.startswith("http")],
        "searchType": scrape_type,
        "resultsLimit": max_results,
    }
    return _run_actor_sync(ACTORS["instagram_scraper"], run_input)


# ─────────────────────────────────────────────
# YouTube tools  (streamers~youtube-scraper)
# ─────────────────────────────────────────────

@mcp.tool()
async def scrape_youtube_search(
    search_query: str,
    max_results: int = 20,
) -> Dict[str, Any]:
    """
    Search YouTube and scrape video results. No API key required.
    Extracts: title, URL, channel name, views, likes, published date, duration, description, tags.

    Actor: streamers/youtube-scraper

    Args:
        search_query (str): YouTube search query, e.g. "python tutorial for beginners".
        max_results (int): Max videos to return (default: 20).

    Returns:
        dict: Video search results.
    """
    run_input = {
        "searchKeywords": search_query,
        "maxResults": max_results,
        "startUrls": [],
    }
    return _run_actor_sync(ACTORS["youtube_scraper"], run_input, timeout_secs=180)


@mcp.tool()
async def scrape_youtube_channel(
    channel_urls: List[str],
    max_videos: int = 20,
) -> Dict[str, Any]:
    """
    Scrape a YouTube channel's metadata and video list. No API key required.
    Extracts channel info (name, subscribers, description) plus per-video:
    title, URL, views, likes, published date, duration, description.

    Actor: streamers/youtube-scraper
    Supports /c/, /channel/, /@handle URL formats.

    Args:
        channel_urls (List[str]): YouTube channel URLs.
            e.g. ["https://www.youtube.com/@mkbhd"]
        max_videos (int): Max videos per channel (default: 20).

    Returns:
        dict: Channel info and video list.
    """
    run_input = {
        "startUrls": [{"url": url} for url in channel_urls],
        "maxResults": max_videos,
        "searchKeywords": "",
    }
    return _run_actor_sync(ACTORS["youtube_scraper"], run_input, timeout_secs=180)


@mcp.tool()
async def scrape_youtube_videos(
    video_urls: List[str],
) -> Dict[str, Any]:
    """
    Scrape detailed metadata from specific YouTube video URLs. No API key required.
    Extracts: title, description, views, likes, comments count, published date,
    channel name, duration, tags, thumbnails.

    Actor: streamers/youtube-scraper

    Args:
        video_urls (List[str]): YouTube video URLs.
            e.g. ["https://www.youtube.com/watch?v=dQw4w9WgXcQ"]

    Returns:
        dict: Video metadata.
    """
    run_input = {
        "startUrls": [{"url": url} for url in video_urls],
        "maxResults": len(video_urls),
        "searchKeywords": "",
    }
    return _run_actor_sync(ACTORS["youtube_scraper"], run_input, timeout_secs=180)


@mcp.tool()
async def scrape_youtube_playlist(
    playlist_urls: List[str],
    max_videos: int = 50,
) -> Dict[str, Any]:
    """
    Scrape all videos from a YouTube playlist. No API key required.
    Extracts: video title, URL, views, published date, channel, duration for each video.

    Actor: streamers/youtube-scraper

    Args:
        playlist_urls (List[str]): YouTube playlist URLs.
            e.g. ["https://www.youtube.com/playlist?list=PLxxx"]
        max_videos (int): Max videos to return (default: 50).

    Returns:
        dict: Videos in the playlist.
    """
    run_input = {
        "startUrls": [{"url": url} for url in playlist_urls],
        "maxResults": max_videos,
        "searchKeywords": "",
    }
    return _run_actor_sync(ACTORS["youtube_scraper"], run_input, timeout_secs=180)


@mcp.tool()
async def scrape_youtube_comments(
    video_urls: List[str],
    max_comments: int = 50,
) -> Dict[str, Any]:
    """
    Scrape comments from YouTube videos. No API key required.
    Extracts: comment text, author username, likes on comment, published date, reply count.

    Actor: streamers/youtube-comments-scraper

    Args:
        video_urls (List[str]): YouTube video URLs.
            e.g. ["https://www.youtube.com/watch?v=dQw4w9WgXcQ"]
        max_comments (int): Max comments per video (default: 50).

    Returns:
        dict: Comment data.
    """
    run_input = {
        "startUrls": [{"url": url} for url in video_urls],
        "maxComments": max_comments,
    }
    return _run_actor_sync(ACTORS["youtube_comments"], run_input, timeout_secs=180)


if __name__ == "__main__":
    mcp.run(transport="stdio")