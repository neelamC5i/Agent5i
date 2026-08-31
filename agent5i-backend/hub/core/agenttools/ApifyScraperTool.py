import os
import re
from typing import Optional
from urllib.parse import urlparse

from dotenv import load_dotenv
from langchain_core.tools import BaseTool
from apify_client import ApifyClient

load_dotenv()

APIFY_API_KEY = os.getenv('APIFY_API_KEY')

VALID_CRAWLER_TYPES = {
    "playwright:adaptive",
    "playwright:firefox",
    "cheerio",
}

VALID_HTML_TRANSFORMERS = {
    "readableTextIfPossible",
    "readableText",
    "extractus",
    "defuddle",
    "none",
}


# Regex to strip blocks that commonly trigger Azure OpenAI content filters.
# Matches: data URIs, base64 blobs, very long unbroken strings (e.g. inline SVGs),
# and leftover HTML/script fragments.
_NOISE_PATTERNS = re.compile(
    r"data:[a-zA-Z0-9+/]+;base64,[A-Za-z0-9+/=\n]{100,}"  # base64 data URIs
    r"|<script[\s\S]*?</script>"                             # leftover script tags
    r"|<style[\s\S]*?</style>"                               # leftover style tags
    r"|!\[.*?\]\(data:image[^)]{100,}\)"                     # markdown images with data URIs
    r"|[A-Za-z0-9+/=]{500,}",                                # long base64 / encoded blobs
    re.IGNORECASE,
)


def _sanitize_content(text: str, max_length: int) -> str:
    """Strip noisy/binary content and truncate to *max_length* characters."""
    text = _NOISE_PATTERNS.sub("", text)
    # Collapse runs of blank lines into a single blank line
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if max_length and len(text) > max_length:
        text = text[:max_length] + "\n\n... [content truncated]"
    return text


class ApifyScraperTool(BaseTool):
    name: str = "ApifyScraper"
    description: str = """
    Crawl and scrape one or more web pages using the Apify Website Content Crawler.
    Supports JavaScript-rendered pages, multi-page crawling, content filtering,
    and multiple output formats (Markdown / HTML).

    input: A URL string (required) with optional crawl and content-extraction parameters:
      - url (str): The starting URL to scrape.
      - max_crawl_pages (int): Max pages to crawl (default 1 for single-page scrape).
      - max_crawl_depth (int): Max link-follow depth from the start URL (default 0).
      - crawler_type (str): "playwright:adaptive" (default), "playwright:firefox", or "cheerio".
      - html_transformer (str): "readableText" (default), "readableTextIfPossible", "extractus", "defuddle", or "none".
      - only_main_content (bool): Remove nav/footer/header/ads before extraction (default True).
      - remove_elements_css_selector (str): Extra CSS selectors for elements to remove.
      - keep_elements_css_selector (str): CSS selectors for elements to keep (everything else removed).
      - include_url_globs (list[str]): Glob patterns for URLs to include in the crawl.
      - exclude_url_globs (list[str]): Glob patterns for URLs to exclude from the crawl.
      - use_sitemaps (bool): Load URLs from the site's sitemap (default False).
      - dynamic_content_wait_secs (int): Seconds to wait for JS content to load (default 10).
      - wait_for_selector (str): CSS selector to wait for before extracting content.
      - remove_cookie_warnings (bool): Attempt to dismiss cookie dialogs (default True).
      - block_media (bool): Block images/fonts/videos for faster headless crawling (default False).
      - max_scroll_height_pixels (int): Max scroll distance in px (default 5000, 0 disables).
      - request_timeout_secs (int): Per-request timeout in seconds (default 60).
      - max_request_retries (int): Retries on network/server errors (default 3).
      - save_html (bool): Also return the cleaned HTML alongside Markdown (default False).
      - max_results (int): Max pages/files stored in result (default same as max_crawl_pages).
      - respect_robots_txt (bool): Honour robots.txt rules (default True).
      - click_elements_css_selector (str): CSS selector for elements to click/expand before extraction.
      - max_content_length (int): Max characters of content to return per page (default 10000). Prevents large pages from triggering LLM content filters.

    output: A dict mapping each scraped URL to its content dict {"markdown": ..., "html": ...},
            or an error message string if the scrape fails.
    """

    def _normalize_url(self, url: str) -> str:
        """Normalize a URL by adding https:// scheme if missing."""
        url = url.strip()
        if not url:
            return url
        parsed = urlparse(url)
        if not parsed.scheme:
            url = "https://" + url
        return url

    def _run(
        self,
        url: str,
        max_crawl_pages: int = 1,
        max_crawl_depth: int = 0,
        crawler_type: str = "playwright:adaptive",
        html_transformer: str = "readableText",
        only_main_content: bool = True,
        remove_elements_css_selector: Optional[str] = None,
        keep_elements_css_selector: Optional[str] = None,
        include_url_globs: Optional[list[str]] = None,
        exclude_url_globs: Optional[list[str]] = None,
        use_sitemaps: bool = False,
        dynamic_content_wait_secs: int = 10,
        wait_for_selector: Optional[str] = None,
        remove_cookie_warnings: bool = True,
        block_media: bool = False,
        max_scroll_height_pixels: int = 5000,
        request_timeout_secs: int = 60,
        max_request_retries: int = 3,
        save_html: bool = False,
        max_results: Optional[int] = None,
        respect_robots_txt: bool = True,
        click_elements_css_selector: Optional[str] = None,
        max_content_length: int = 10000,
    ) -> dict | str:
        """
        Crawl one or more pages starting from *url* and return extracted content.

        Args:
            url: The starting web page URL (scheme added automatically if missing).
            max_crawl_pages: Maximum number of pages the crawler will visit. Set to
                1 for a single-page scrape, increase for multi-page crawls.
            max_crawl_depth: Maximum link depth from the start URL. 0 means only the
                start URL itself is crawled.
            crawler_type: The crawling engine to use. One of:
                - "playwright:adaptive" (default) — fast, renders JS when needed.
                - "playwright:firefox" — reliable headless browser, always renders JS.
                - "cheerio" — fastest raw HTTP client, no JS rendering.
            html_transformer: Algorithm for cleaning/transforming HTML before
                content extraction. One of: "readableText" (default, aggressive
                cleanup), "readableTextIfPossible" (falls back to raw HTML),
                "extractus", "defuddle", or "none".
            only_main_content: If True, default CSS selectors for nav, footer,
                header, ads, and cookie banners are removed.
            remove_elements_css_selector: Additional CSS selectors for elements to
                strip before extraction (merged with defaults when only_main_content
                is True).
            keep_elements_css_selector: CSS selectors for the *only* elements to
                keep; everything else is removed.
            include_url_globs: Glob patterns for URLs to include beyond the start
                URL subtree (e.g. ["https://example.com/blog/**"]).
            exclude_url_globs: Glob patterns for URLs to skip during crawling.
            use_sitemaps: If True, discover additional URLs from the site's sitemap.
            dynamic_content_wait_secs: Max seconds to wait for dynamic/JS content to
                load (ignored for the cheerio crawler).
            wait_for_selector: A CSS selector the crawler must see before extracting.
                If it doesn't appear within dynamic_content_wait_secs the request is
                retried.
            remove_cookie_warnings: Attempt to dismiss cookie consent dialogs
                (headless browsers only).
            block_media: Block images, fonts, stylesheets, and videos for speed
                (headless browsers only).
            max_scroll_height_pixels: Max scroll distance in pixels before stopping.
                Set to 0 to disable scrolling.
            request_timeout_secs: Per-request timeout in seconds (1–600).
            max_request_retries: How many times to retry a failed request (0–20).
            save_html: If True, cleaned HTML is included alongside Markdown in the
                output.
            max_results: Cap on the number of pages/files stored in the output.
                Defaults to max_crawl_pages.
            respect_robots_txt: Honour the target site's robots.txt.
            click_elements_css_selector: CSS selector for elements to click/expand
                before extraction (e.g. '[aria-expanded="false"]').
            max_content_length: Maximum characters of content returned per page.
                Larger pages are truncated. Helps prevent downstream LLM content
                filter triggers from noisy/long web content. Set to 0 to disable.

        Returns:
            dict: Maps each scraped URL to a content dict, e.g.
                {"https://example.com": {"markdown": "# Title\\n...", "html": "<h1>..."}}.
                The "html" key is present only when save_html=True.
            str:  An error message if the crawl fails.
        """
        try:
            url = self._normalize_url(url)
            if not url:
                return "Error: empty URL provided."

            if crawler_type not in VALID_CRAWLER_TYPES:
                return (
                    f"Error: invalid crawler_type '{crawler_type}'. "
                    f"Must be one of {sorted(VALID_CRAWLER_TYPES)}."
                )
            if html_transformer not in VALID_HTML_TRANSFORMERS:
                return (
                    f"Error: invalid html_transformer '{html_transformer}'. "
                    f"Must be one of {sorted(VALID_HTML_TRANSFORMERS)}."
                )

            client = ApifyClient(token=APIFY_API_KEY)

            # --- Build CSS selector for element removal ---
            default_remove = (
                "nav, footer, header, .ads, .cookie-banner, #cookie-notice"
                if only_main_content
                else ""
            )
            if remove_elements_css_selector:
                remove_css = (
                    f"{default_remove}, {remove_elements_css_selector}"
                    if default_remove
                    else remove_elements_css_selector
                )
            else:
                remove_css = default_remove

            # --- Determine output formats ---
            output_formats = ["markdown"]
            if save_html:
                output_formats.append("html")

            # --- Assemble actor input ---
            run_input: dict = {
                "startUrls": [{"url": url}],
                "maxCrawlPages": max_crawl_pages,
                "maxCrawlDepth": max_crawl_depth,
                "crawlerType": crawler_type,
                "outputFormats": output_formats,
                "htmlTransformer": html_transformer,
                "removeElementsCssSelector": remove_css,
                "removeCookieWarnings": remove_cookie_warnings,
                "blockMedia": block_media,
                "dynamicContentWaitSecs": dynamic_content_wait_secs,
                "maxScrollHeightPixels": max_scroll_height_pixels,
                "requestTimeoutSecs": request_timeout_secs,
                "maxRequestRetries": max_request_retries,
                "respectRobotsTxtFile": respect_robots_txt,
                "useSitemaps": use_sitemaps,
                "maxResults": max_results if max_results is not None else max_crawl_pages,
            }

            if keep_elements_css_selector:
                run_input["keepElementsCssSelector"] = keep_elements_css_selector
            if include_url_globs:
                run_input["includeUrlGlobs"] = include_url_globs
            if exclude_url_globs:
                run_input["excludeUrlGlobs"] = exclude_url_globs
            if wait_for_selector:
                run_input["waitForSelector"] = wait_for_selector
            if click_elements_css_selector:
                run_input["clickElementsCssSelector"] = click_elements_css_selector

            run = client.actor("apify/website-content-crawler").call(
                run_input=run_input
            )

            # --- Collect results ---
            items = list(
                client.dataset(run["defaultDatasetId"]).iterate_items()
            )

            if not items:
                return f"Error: No content returned for {url}"

            results: dict = {}
            for item in items:
                page_url = item.get("url", url)
                raw_md = item.get("markdown") or item.get("text") or ""
                content: dict = {
                    "markdown": _sanitize_content(raw_md, max_content_length),
                }
                if save_html:
                    raw_html = item.get("html", "")
                    content["html"] = _sanitize_content(raw_html, max_content_length)
                results[page_url] = content

            return results

        except Exception as e:
            return f"Error scraping {url}: {e}"