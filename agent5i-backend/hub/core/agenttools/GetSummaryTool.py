"""
Summarize uploaded files using Google Gemini (google-genai SDK).
"""

import os
import time
from urllib.parse import unquote, urlparse

import google.genai as genai
from dotenv import load_dotenv
from langchain_core.tools import BaseTool

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

client = genai.Client(
    api_key=api_key,
    http_options={"timeout": 600_000},
)


def _wait_for_active(file_name: str, timeout: int = 600):
    start = time.time()
    while True:
        file = client.files.get(name=file_name)
        if file.state.name == "ACTIVE":
            return file
        if file.state.name in ("FAILED", "EXPIRED"):
            raise RuntimeError(f"File unusable: {file.state.name}")
        if time.time() - start > timeout:
            raise TimeoutError("File did not become ACTIVE")
        time.sleep(2)


def _resolve_local_path(path_or_uri: str) -> str:
    """Turn file:// URIs and relative paths into an absolute filesystem path."""
    raw = (path_or_uri or "").strip()
    if not raw:
        raise ValueError("Empty file path")

    if raw.lower().startswith("file:"):
        parsed = urlparse(raw)
        netloc = (parsed.netloc or "").lower()
        path = unquote(parsed.path or "")
        if netloc and netloc != "localhost":
            # e.g. file://server/share/path → //server/share/path (Windows UNC-style)
            path = f"//{parsed.netloc}{path}" if path.startswith("/") else f"//{parsed.netloc}/{path}"
        # file:///C:/... on Windows yields path "/C:/..."
        if os.name == "nt" and len(path) >= 3 and path[0] == "/" and path[2] == ":":
            path = path[1:]
        local = path
    else:
        local = raw

    local = os.path.abspath(os.path.expanduser(os.path.normpath(local)))
    if not os.path.isfile(local):
        raise FileNotFoundError(f"Not a readable file: {local}")
    return local


class GetSummaryTool(BaseTool):
    """Get summary of any file provided using Google Generative AI."""

    name: str = "get_summary"
    description: str = (
        "Get summary of any file provided using Google Generative AI. "
        "This tool is useful for summarizing text, images, and other files. "
        "Input: Local path or file:// URI of the file to summarize. "
        "Output: Summary of the file."
    )

    def _run(
        self,
        url: str,
        prompt: str,
    ) -> str:
        """Use the tool."""
        local_path = _resolve_local_path(url)
        uploaded = client.files.upload(file=local_path)
        file1 = _wait_for_active(uploaded.name)
        try:
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=[prompt, file1],
            )
            return response.text
        finally:
            client.files.delete(name=file1.name)

    async def _arun(self, url: str, prompt: str):
        """Use the tool asynchronously."""
        return self._run(url, prompt)
