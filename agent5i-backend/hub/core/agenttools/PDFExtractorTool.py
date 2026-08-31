"""
PDF Extractor Tool - Extracts text content and normalized creation date from a PDF file.
Mirrors the JS normalizeDate / extractRawDate logic.
"""

import re
import logging
from datetime import datetime
from pathlib import Path
from typing import Type
from urllib.parse import unquote, urlparse

import fitz  # PyMuPDF
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

logger = logging.getLogger(__name__)


def _resolve_local_pdf_path(path_or_uri: str) -> str:
    """Resolve input path/URI to a readable local PDF file path."""
    raw = (path_or_uri or "").strip()
    if not raw:
        raise ValueError("Empty file path")

    if raw.lower().startswith("file:"):
        parsed = urlparse(raw)
        netloc = (parsed.netloc or "").lower()
        path = unquote(parsed.path or "")
        if netloc and netloc != "localhost":
            path = (
                f"//{parsed.netloc}{path}"
                if path.startswith("/")
                else f"//{parsed.netloc}/{path}"
            )
        local_raw = path
    else:
        local_raw = raw

    normalized = Path(local_raw).expanduser()
    if normalized.is_file():
        return str(normalized.resolve())

    repo_root = Path(__file__).resolve().parents[3]
    candidates = []

    # Resolve relative paths against common project roots.
    if not normalized.is_absolute():
        candidates.extend(
            [
                Path.cwd() / normalized,
                repo_root / normalized,
                repo_root / "static" / normalized,
                repo_root / "static" / "users" / normalized,
            ]
        )

    for candidate in candidates:
        candidate = candidate.expanduser()
        if candidate.is_file():
            return str(candidate.resolve())

    # Uploaded files are usually provided as plain filenames.
    if "/" not in raw and "\\" not in raw:
        matches = sorted(
            (repo_root / "static" / "users").glob(f"**/{raw}"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if matches:
            return str(matches[0].resolve())

    raise FileNotFoundError(f"PDF file not found: {path_or_uri}")


# ---------------------------------------------------------------------------
# Date helpers (mirrors JS normalizeDate + extractRawDate)
# ---------------------------------------------------------------------------

def _normalize_date(raw: str) -> str | None:
    """
    Normalize any raw date string into "MMM DD, YYYY" (e.g. "Nov 14, 2025").
    Handles:
      1. PDF-style dates: D:YYYYMMDDHHmmSS...
      2. Pure ISO date: YYYY-MM-DD
      3. Generic ISO-like strings (e.g. 2025-08-25T10:55:20+05:30)
    """
    if not raw or not isinstance(raw, str):
        return None
    raw = raw.strip()

    def _fmt(dt: datetime) -> str:
        return f"{dt.strftime('%b')} {dt.day}, {dt.year}"

    # 1) PDF-style: D:YYYYMMDDHHmmSS
    pdf_match = re.match(r"^D:(\d{4})(\d{2})(\d{2})", raw)
    if pdf_match:
        y, m, d = pdf_match.group(1), pdf_match.group(2), pdf_match.group(3)
        try:
            parsed = datetime.strptime(f"{y}-{m}-{d}", "%Y-%m-%d")
            return _fmt(parsed)
        except ValueError:
            pass

    # 2) Pure YYYY-MM-DD
    iso_only = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", raw)
    if iso_only:
        try:
            parsed = datetime.strptime(raw, "%Y-%m-%d")
            return _fmt(parsed)
        except ValueError:
            pass

    # 3) Generic ISO-like (strip timezone offset for parsing)
    sanitized = re.sub(r"([+-]\d{2}:\d{2}|Z)$", "", raw).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(sanitized, fmt)
            return _fmt(parsed)
        except ValueError:
            continue

    return None


def _extract_raw_date(metadata: dict) -> str | None:
    """
    Extract the best available raw date from PyMuPDF metadata dict.
    PyMuPDF exposes: creationDate, modDate (PDF info fields).
    Also checks lowercase xmp-style keys.
    Mirrors JS extractRawDate logic.
    """
    # 1) Prefer creationDate, then modDate (PyMuPDF key names)
    for key in ("creationDate", "modDate", "CreationDate", "ModDate"):
        val = metadata.get(key, "")
        if val and isinstance(val, str) and val.strip():
            return val.strip()

    # 2) XMP / other metadata candidates
    xmp_candidates = [
        "xmp:createdate",
        "xmp:modifydate",
        "xmp:metadatadate",
    ]
    for key in xmp_candidates:
        val = metadata.get(key, "")
        if val and isinstance(val, str) and val.lower() != "unidentified":
            return val.strip()

    return None


# ---------------------------------------------------------------------------
# Tool
# ---------------------------------------------------------------------------

class PDFExtractorInput(BaseModel):
    file_path: str = Field(
        description="Local path or file:// URI to the PDF file to extract content from."
    )


class PDFExtractorTool(BaseTool):
    """Extracts text and normalized date from a PDF file using PyMuPDF."""

    name: str = "pdf_extractor"
    description: str = (
        "Extracts the full text content and creation/modification date from a PDF file. "
        "The date is normalized to 'MMM DD, YYYY' format (e.g. 'Nov 14, 2025'). "
        "Input: local path or file:// URI to a PDF file. "
        "Output: the normalized date (Date2) and full extracted text (Content)."
    )
    args_schema: Type[BaseModel] = PDFExtractorInput

    def _run(self, file_path: str) -> str:
        logger.info("pdf_extractor called: %s", file_path)
        try:
            resolved_file_path = _resolve_local_pdf_path(file_path)
            logger.info("pdf_extractor resolved path: %s", resolved_file_path)
            doc = fitz.open(resolved_file_path)
        except Exception as e:
            return f"Error opening PDF: {e}"

        try:
            metadata = doc.metadata or {}

            # Extract and normalize date
            raw_date = _extract_raw_date(metadata)
            date2 = _normalize_date(raw_date) or ""

            # Extract full text from all pages
            text_parts = []
            for page in doc:
                text_parts.append(page.get_text())
            content = "\n".join(text_parts).strip()

        finally:
            doc.close()

        lines = []
        if date2:
            lines.append(f"Date: {date2}")
        lines.append(f"\nContent:\n{content}" if content else "\nContent: (no text found)")
        return "\n".join(lines)

    async def _arun(self, file_path: str) -> str:
        return self._run(file_path)
