"""
YouTube Video Tool
Fetches publish date, description, and transcript from a YouTube video URL.
Uses pytubefix for metadata and youtube-transcript-api for transcript content.
  publishDate → Date (after formatting)
  transcript (fallback: description) → Content (for summarization)
"""

import logging
import re
from typing import Type

from dotenv import load_dotenv
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field
from pytubefix import YouTube
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound

load_dotenv()

logger = logging.getLogger(__name__)


def _extract_video_id(url: str) -> str | None:
    """Extract YouTube video ID from various URL formats."""
    patterns = [
        r"(?:v=|youtu\.be/|/embed/|/shorts/)([A-Za-z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


class YoutubeScraperInput(BaseModel):
    url: str = Field(
        description="A YouTube video URL (youtube.com/watch?v=, youtu.be, /shorts)."
    )


class YoutubeScraperTool(BaseTool):
    """Fetches publish date, description, and transcript from a YouTube video."""

    name: str = "youtube_scraper"
    description: str = (
        "Fetches the title, publish date, transcript, and description of a YouTube video. "
        "Input: a YouTube video URL (watch?v=, youtu.be, or /shorts). "
        "Output: Title, PublishDate (ISO format), Transcript (if available), and Description."
    )
    args_schema: Type[BaseModel] = YoutubeScraperInput

    def _run(self, url: str) -> str:
        logger.info("youtube_scraper called: %s", url)
        try:
            yt = YouTube(url)
            title = yt.title or ""
            publish_date = yt.publish_date.isoformat() if yt.publish_date else ""
            description = yt.description or ""
        except Exception as e:
            logger.error("youtube_scraper metadata error: %s", e)
            return f"Error fetching YouTube video metadata: {e}"

        # Fetch transcript
        transcript_text = ""
        video_id = _extract_video_id(url)
        if video_id:
            try:
                transcript_list = YouTubeTranscriptApi.get_transcript(
                    video_id, languages=["en", "en-US", "en-GB"]
                )
                transcript_text = " ".join(
                    entry["text"] for entry in transcript_list if entry.get("text")
                ).strip()
                logger.info("youtube_scraper transcript fetched for: %s", video_id)
            except (TranscriptsDisabled, NoTranscriptFound):
                logger.info("youtube_scraper no transcript available for: %s", video_id)
            except Exception as e:
                logger.warning("youtube_scraper transcript error for %s: %s", video_id, e)

        parts = []
        if title:
            parts.append(f"Title: {title}")
        if publish_date:
            parts.append(f"PublishDate: {publish_date}")
        if transcript_text:
            parts.append(f"Transcript:\n{transcript_text}")
        elif description:
            # Fall back to description if no transcript is available
            parts.append(f"Description:\n{description}")

        return "\n".join(parts) if parts else "No data found for this video."

    async def _arun(self, url: str) -> str:
        return self._run(url)

