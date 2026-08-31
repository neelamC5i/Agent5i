"""
Parser registry + runner for planner upload pipeline.

Provides:
  - ExtractionResult: typed parser output contract (Pydantic)
  - Parser dispatch: maps doc_type → parser function
  - parse_document: downloads blob → parses → returns structured result
  - run_parse_job: processes a ParseJob row end-to-end

Each parser accepts a local file path and returns a dict with at minimum:
    {nodes, edges, swimlanes, unclear, process_name, confidence}

The parsers are:
  - pdf: multi-pass (text + table + VLM grounded extraction)
  - image: preprocessed VLM with quality-gated retry
  - bpmn: deterministic XML parsing (no LLM needed)
  - vsdx: Visio XML extraction (deterministic + VLM fallback for images)
  - celonis_csv / celonis_xlsx / celonis_json: process-mining event logs

Parser dependencies (fitz/PyMuPDF, pdfplumber, lxml, Pillow, openpyxl) are
imported lazily at dispatch time so this module stays cheap to import.
"""

from __future__ import annotations

import io
import json
import logging
import multiprocessing
import re
import traceback
from collections import Counter
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from django.conf import settings
from django.utils import timezone as dj_timezone
from pydantic import BaseModel, ConfigDict, Field, field_validator

logger = logging.getLogger(__name__)


# ===========================================================================
# Contracts
# ===========================================================================


class Node(BaseModel):
    """A single process node."""
    model_config = ConfigDict(extra="allow")
    id: str
    label: Optional[str] = None
    type: Optional[str] = None
    swimlane: Optional[str] = None


class Edge(BaseModel):
    """A directed connection between two nodes."""
    model_config = ConfigDict(extra="allow")
    source: str
    target: str
    label: Optional[str] = None


class ExtractionResult(BaseModel):
    """Normalised parser output."""
    model_config = ConfigDict(extra="allow")

    source: Optional[str] = None
    process_name: Optional[str] = None
    swimlanes: List[Any] = Field(default_factory=list)
    nodes: List[Any] = Field(default_factory=list)
    edges: List[Any] = Field(default_factory=list)
    unclear: List[Any] = Field(default_factory=list)
    confidence: Optional[float] = None
    summary: Optional[str] = None

    @field_validator("confidence")
    @classmethod
    def _clamp_confidence(cls, v: Optional[float]) -> Optional[float]:
        if v is None:
            return None
        try:
            f = float(v)
        except (TypeError, ValueError):
            return None
        return max(0.0, min(1.0, f))

    def to_storage_dict(self) -> Dict[str, Any]:
        """Serialise for UploadedDocument.extracted (JSONField)."""
        return self.model_dump(mode="json", exclude_none=False)


def normalize_parser_output(payload: Dict[str, Any]) -> ExtractionResult:
    """Wrap a parser's raw dict in an ExtractionResult."""
    return ExtractionResult.model_validate(payload)


# ===========================================================================
# VLM extractor (uses planner's LLM client)
# ===========================================================================

_VLM_SYSTEM = (
    "You are a process-mining analyst. Given screenshots of a business process "
    "diagram, extract the workflow as structured JSON. Your job is to do your "
    "BEST EFFORT to capture every recognizable step, even if some labels are "
    "abbreviated, partially obscured, or hand-drawn. Empty output is a failure "
    "mode — only return empty arrays if there is genuinely no recognizable "
    "process content (e.g. a blank page or unrelated screenshot). For "
    "individual steps whose exact wording you can't read, use a short "
    "best-guess label and add a note to the 'unclear' array — never skip the "
    "step entirely. When the user provides ground-truth text extracted from "
    "the source, ALWAYS prefer those exact labels over your own OCR — copy "
    "them verbatim when they match what you see in the image."
)

_VLM_USER_PROMPT_BASE = """Extract the process from these images and return JSON ONLY (no prose, no markdown).

Schema:
{
  "process_name": "<short title>",
  "swimlanes": ["<name>", ...],
  "nodes": [
    {
      "id": "<short stable id, e.g. n1>",
      "name": "<human-readable label>",
      "type": "task" | "start" | "end" | "decision" | "subprocess",
      "kind": "event" | "activity" | "decision" | "subprocess",
      "swimlane": "<one of swimlanes or null>",
      "decision_point": true | false
    }
  ],
  "edges": [
    {"source": "<node id>", "target": "<node id>", "label": "<optional condition>"}
  ],
  "unclear": ["<short note about anything ambiguous>"]
}

Rules:
- ALWAYS attempt extraction. If you can see boxes / arrows / swimlanes, you MUST produce nodes and edges.
- For dense diagrams, capture the major steps and their connections.
- For unreadable labels, use a short best-guess name and mention the uncertainty in 'unclear'.
- Type="start"/"end" with kind="event" ONLY for explicit BPMN-style start/end shapes.
- Real business steps are type="task" with kind="activity".
- Decisions have decision_point=true and at least two outgoing edges with branch labels.
- Empty nodes/edges is only acceptable if the image contains no process content at all.
"""


class VlmExtractionFailed(Exception):
    """Raised when the VLM call itself fails."""


class ParserTimeout(Exception):
    """Raised when a single parse exceeds PARSER_TIMEOUT_SECONDS."""


def _extract_from_images(
    images: List[bytes],
    image_mime: str = "image/png",
    *,
    grounding_text: Optional[str] = None,
    candidate_labels: Optional[Sequence[str]] = None,
    process_name_hint: Optional[str] = None,
    swimlane_hints: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Send images to the VLM and return extracted process data."""
    from planner.services.llm import get_llm_client

    client = get_llm_client()

    # Build user prompt with optional grounding
    user_prompt = _VLM_USER_PROMPT_BASE
    if process_name_hint:
        user_prompt += f"\n\nProcess name hint: {process_name_hint}"
    if swimlane_hints:
        user_prompt += f"\n\nKnown swimlanes: {', '.join(swimlane_hints)}"
    if candidate_labels:
        user_prompt += f"\n\nCandidate labels from text layer (use these verbatim when matched): {', '.join(candidate_labels[:80])}"
    if grounding_text:
        user_prompt += f"\n\nExtracted text from source:\n{grounding_text[:4000]}"

    try:
        response = client.vision_completion(
            prompt=user_prompt,
            images=images,
            system_message=_VLM_SYSTEM,
            image_mime=image_mime,
            max_tokens=4000,
            response_format={"type": "json_object"},
        )
    except Exception as exc:
        raise VlmExtractionFailed(f"VLM call failed: {exc}") from exc

    content = response.get("content", "")
    result = client.extract_json_from_response(content)
    if not result:
        raise VlmExtractionFailed("VLM returned no parseable JSON")

    # Score confidence based on node count and grounding overlap
    nodes = result.get("nodes") or []
    confidence = _score_vlm_confidence(nodes, candidate_labels or [])
    result["_confidence"] = confidence
    return result


def _score_vlm_confidence(
    nodes: List[Dict[str, Any]],
    candidate_labels: Sequence[str],
) -> float:
    """Score how well VLM output matches grounding labels."""
    if not nodes:
        return 0.0
    base = min(1.0, len(nodes) / 5.0) * 0.5  # more nodes = more confident

    if not candidate_labels:
        return base

    # Check label overlap
    labels_lc = {c.lower() for c in candidate_labels}
    matches = 0
    for n in nodes:
        name = (n.get("name") or n.get("label") or "").lower().strip()
        if name and any(name in lbl or lbl in name for lbl in labels_lc):
            matches += 1
    overlap = matches / max(1, len(nodes))
    return min(1.0, base + overlap * 0.5)


# ===========================================================================
# Image size cap helper
# ===========================================================================

_VLM_MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB


def _cap_image_bytes(
    raw: bytes,
    *,
    source_mime: str = "image/png",
    force_jpeg: bool = False,
) -> Tuple[bytes, str]:
    """Return image bytes capped for VLM payload size."""
    from PIL import Image, ImageOps

    max_bytes = _VLM_MAX_IMAGE_BYTES
    if len(raw) <= max_bytes and not force_jpeg:
        return raw, source_mime

    try:
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "L"):
                background = Image.new("RGB", img.size, "white")
                if "A" in img.getbands():
                    background.paste(img, mask=img.getchannel("A"))
                    img = background
                else:
                    img = img.convert("RGB")

            # Progressive downscale until under limit
            for quality in (92, 80, 65, 50):
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=quality, optimize=True)
                if buf.tell() <= max_bytes:
                    return buf.getvalue(), "image/jpeg"
                # Shrink by 25% and retry
                w, h = img.size
                img = img.resize((max(1, int(w * 0.75)), max(1, int(h * 0.75))), Image.LANCZOS)

            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=40, optimize=True)
            return buf.getvalue(), "image/jpeg"
    except Exception:
        logger.warning("Image cap failed; returning original")
        return raw, source_mime


# ===========================================================================
# PDF Parser
# ===========================================================================

# Words that often appear in process-diagram nodes
_DIAGRAM_VERBS = re.compile(
    r"\b(start|begin|end|approve|reject|review|check|verify|validate|submit|"
    r"send|receive|process|create|update|delete|notify|escalate|decide|"
    r"complete|confirm|reconcile|invoice|order|request|ship|deliver|"
    r"customer|vendor|supplier|warehouse)\b",
    re.IGNORECASE,
)

MAX_VLM_PAGES = 8
RENDER_DPI = 180
TEXT_STORE_CAP = 80_000
PROSE_WORDS_PER_PAGE = 350

# Minimum fuzzy similarity for snapping a VLM-extracted label onto a catalog
# candidate label. Below this we keep the VLM label as-is. (Companion to the
# similarity thresholds in reimagination/repair_helpers.py.)
_MIN_LABEL_RECONCILE_SIMILARITY = 0.86


def parse_pdf(file_path: str) -> Dict[str, Any]:
    """Multi-pass PDF parser: text + tables + VLM grounded extraction."""
    import fitz  # PyMuPDF

    fitz_doc = fitz.open(file_path)
    plumber_doc = None
    try:
        page_count = fitz_doc.page_count

        try:
            import pdfplumber
            plumber_doc = pdfplumber.open(file_path)
        except Exception:
            logger.warning("pdfplumber unavailable; degraded extraction")
            plumber_doc = None

        # Per-page scanning
        pages: List[Dict[str, Any]] = []
        for idx in range(page_count):
            pages.append(
                _scan_pdf_page(
                    fitz_page=fitz_doc.load_page(idx),
                    plumber_page=plumber_doc.pages[idx] if plumber_doc else None,
                    page_index=idx,
                )
            )

        # Select pages for VLM
        selected = _select_pages_for_vlm(pages, cap=MAX_VLM_PAGES)
        images: List[bytes] = []
        for p in selected:
            try:
                pix = fitz_doc.load_page(p["index"]).get_pixmap(dpi=RENDER_DPI, alpha=False)
                capped, _mime = _cap_image_bytes(
                    pix.tobytes("png"), source_mime="image/png", force_jpeg=True,
                )
                images.append(capped)
            except Exception:
                logger.exception("Failed to rasterise page %d", p["index"])

        # Grounding context
        candidate_labels = _harvest_candidate_labels(selected)
        swimlane_hints = _harvest_swimlane_hints(pages)
        process_name_hint = _harvest_process_name_hint(pages, file_path)

        grounding_text = "\n\n---PAGE---\n\n".join(
            (p["text"] or "").strip() for p in selected if p.get("text")
        )

        # VLM call
        if images:
            try:
                vlm = _extract_from_images(
                    images,
                    image_mime="image/jpeg",
                    grounding_text=grounding_text or None,
                    candidate_labels=candidate_labels or None,
                    process_name_hint=process_name_hint or None,
                    swimlane_hints=swimlane_hints or None,
                )
            except VlmExtractionFailed as exc:
                logger.warning(
                    "PDF VLM extraction failed — falling back to 0 nodes / 0 "
                    "edges (text-only signals only). Any flowchart diagrams in "
                    "this document will be lost; a retry may recover them. %s",
                    exc,
                )
                vlm = {
                    "process_name": process_name_hint or "",
                    "swimlanes": list(swimlane_hints),
                    "nodes": [], "edges": [],
                    "unclear": [f"Vision model unavailable: {exc}"],
                    "_confidence": 0.0,
                }
        else:
            vlm = {
                "process_name": process_name_hint or "",
                "swimlanes": list(swimlane_hints),
                "nodes": [], "edges": [],
                "unclear": [], "_confidence": 0.0,
            }

        # Reconcile
        reconciled_nodes = _reconcile_labels(vlm.get("nodes") or [], candidate_labels)
        process_name = (vlm.get("process_name") or process_name_hint or "").strip()
        swimlanes = list(set((vlm.get("swimlanes") or []) + swimlane_hints))

        raw_text = "\n\n---PAGE---\n\n".join(
            f"[p{p['index']+1}] {p['text']}".strip() for p in pages if p.get("text")
        )[:TEXT_STORE_CAP]

        unclear = list(vlm.get("unclear") or [])
        table_count = sum(len(p.get("tables") or []) for p in pages)
        if not reconciled_nodes and table_count:
            unclear.append(
                f"No process diagram detected. Found {table_count} table(s)."
            )

        confidence = float(vlm.get("_confidence") or 0.0)
        return {
            "source": "pdf",
            "process_name": process_name,
            "swimlanes": swimlanes,
            "nodes": reconciled_nodes,
            "edges": vlm.get("edges") or [],
            "unclear": unclear,
            "raw_text": raw_text,
            "page_count": page_count,
            "confidence": confidence,
            "summary": (
                f"PDF: {page_count} page(s), {len(selected)} sent to VLM, "
                f"{len(reconciled_nodes)} nodes, confidence={confidence:.2f}"
            ),
        }
    finally:
        try:
            fitz_doc.close()
        except Exception:
            pass
        try:
            if plumber_doc is not None:
                plumber_doc.close()
        except Exception:
            pass


def _scan_pdf_page(*, fitz_page, plumber_page, page_index: int) -> Dict[str, Any]:
    """Collect signals about one page."""
    try:
        text = fitz_page.get_text("text") or ""
    except Exception:
        text = ""

    try:
        words = fitz_page.get_text("words") or []
    except Exception:
        words = []

    try:
        drawings = fitz_page.get_drawings() or []
    except Exception:
        drawings = []

    try:
        images = fitz_page.get_images(full=True) or []
    except Exception:
        images = []

    width, height = float(fitz_page.rect.width), float(fitz_page.rect.height)
    page_area = max(1.0, width * height)

    tables: List[List[List[str]]] = []
    short_lines: List[str] = []
    if plumber_page is not None:
        try:
            tables = [
                [[str(c) if c is not None else "" for c in row] for row in tbl]
                for tbl in (plumber_page.extract_tables() or [])
                if tbl
            ]
        except Exception:
            tables = []
        try:
            for w in (plumber_page.extract_words(use_text_flow=False) or []):
                txt = (w.get("text") or "").strip()
                if 2 <= len(txt) <= 60:
                    short_lines.append(txt)
        except Exception:
            pass

    # Vector ink coverage
    ink_area = 0.0
    for d in drawings:
        rect = d.get("rect")
        if rect is None:
            continue
        try:
            ink_area += float(rect.width) * float(rect.height)
        except Exception:
            continue
    ink_density = min(1.0, ink_area / page_area)

    word_lengths = [len((w[4] or "").strip()) for w in words if len(w) > 4]
    short_word_count = sum(1 for L in word_lengths if 2 <= L <= 30)
    total_words = len(word_lengths)

    # Heuristic diagram score
    score = 0.0
    score += 0.40 * min(1.0, ink_density * 6.0)
    score += 0.25 * min(1.0, len(images) / 4.0)
    score += 0.15 * min(1.0, len(drawings) / 50.0)
    if total_words:
        score += 0.10 * (short_word_count / total_words)
    if 0 < total_words < PROSE_WORDS_PER_PAGE:
        score += 0.05
    if _DIAGRAM_VERBS.search(text or ""):
        score += 0.05

    return {
        "index": page_index,
        "text": text,
        "short_lines": short_lines,
        "tables": tables,
        "drawings": len(drawings),
        "image_count": len(images),
        "ink_density": ink_density,
        "diagram_score": min(1.0, score),
        "total_words": total_words,
    }


def _select_pages_for_vlm(pages: List[Dict[str, Any]], *, cap: int) -> List[Dict[str, Any]]:
    """Choose up to cap pages most likely to contain process content."""
    if not pages:
        return []
    if len(pages) <= cap:
        return list(pages)

    by_score = sorted(pages, key=lambda p: p["diagram_score"], reverse=True)
    picked: Dict[int, Dict[str, Any]] = {pages[0]["index"]: pages[0]}
    for p in by_score:
        if len(picked) >= cap:
            break
        picked[p["index"]] = p
    return sorted(picked.values(), key=lambda p: p["index"])


def _harvest_candidate_labels(selected_pages: List[Dict[str, Any]]) -> List[str]:
    """Build a list of likely node labels from selected pages."""
    bag: Counter = Counter()
    for p in selected_pages:
        for line in p.get("short_lines") or []:
            cleaned = _clean_label(line)
            if cleaned:
                bag[cleaned] += 1
        for tbl in p.get("tables") or []:
            for row in tbl:
                for cell in row:
                    cleaned = _clean_label(cell)
                    if cleaned:
                        bag[cleaned] += 1

    candidates: List[Tuple[str, int]] = []
    for label, freq in bag.items():
        bonus = 2 if _DIAGRAM_VERBS.search(label) else 0
        if " " not in label and freq < 2 and not _DIAGRAM_VERBS.search(label):
            continue
        candidates.append((label, freq + bonus))

    candidates.sort(key=lambda x: x[1], reverse=True)
    return [c[0] for c in candidates[:120]]


def _harvest_swimlane_hints(pages: List[Dict[str, Any]]) -> List[str]:
    """Identify swimlane names from table headers."""
    keywords = {"role", "actor", "department", "owner", "team", "responsible", "swimlane", "lane"}
    lanes: List[str] = []
    for p in pages:
        for tbl in p.get("tables") or []:
            if not tbl or len(tbl[0]) < 2:
                continue
            header = [(c or "").strip().lower() for c in tbl[0]]
            if not any(any(k in h for k in keywords) for h in header):
                continue
            for row in tbl[1:]:
                for cell in row:
                    cleaned = _clean_label(cell)
                    if cleaned and cleaned not in lanes and len(cleaned) <= 40:
                        lanes.append(cleaned)
            if lanes:
                break
        if lanes:
            break
    return lanes[:12]


def _harvest_process_name_hint(pages: List[Dict[str, Any]], file_path: str) -> str:
    """Extract a process name from first page or filename."""
    fallback = Path(file_path).stem.replace("_", " ").replace("-", " ").strip()
    if not pages:
        return fallback
    first_text = (pages[0].get("text") or "").strip()
    if not first_text:
        return fallback
    for raw in first_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if 4 <= len(line) <= 100 and not line.endswith("."):
            stripped = re.sub(r"[•–—:|]+", " ", line).strip()
            if stripped and any(ch.isalpha() for ch in stripped):
                return stripped[:120]
    return fallback


def _reconcile_labels(
    nodes: List[Dict[str, Any]],
    candidate_labels: List[str],
) -> List[Dict[str, Any]]:
    """Snap VLM-extracted labels to closest candidate label."""
    if not candidate_labels:
        return list(nodes)

    from difflib import SequenceMatcher

    by_lc: Dict[str, str] = {c.lower(): c for c in candidate_labels}
    out: List[Dict[str, Any]] = []
    for n in nodes:
        new = dict(n)
        label = (n.get("name") or n.get("label") or "").strip()
        if label:
            snapped = by_lc.get(label.lower())
            if not snapped:
                # Fuzzy match
                label_lc = label.lower()
                best, best_ratio = None, 0.0
                for cand in candidate_labels:
                    ratio = SequenceMatcher(None, label_lc, cand.lower()).ratio()
                    if ratio > best_ratio:
                        best_ratio = ratio
                        best = cand
                if best_ratio >= _MIN_LABEL_RECONCILE_SIMILARITY:
                    snapped = best
            if snapped and snapped != label:
                new["name"] = snapped
                new["label"] = snapped
        out.append(new)
    return out


_NOISE_CHARS = re.compile(r"[^A-Za-z0-9 &/_'\-\(\),\.]+")


def _clean_label(text: str) -> str:
    s = (text or "").strip()
    if not s:
        return ""
    s = _NOISE_CHARS.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip(" -–—:")
    if not s or len(s) < 2 or len(s) > 80:
        return ""
    return s


# ===========================================================================
# Image Parser
# ===========================================================================

MAX_EDGE_PX = 2200
RETRY_CONFIDENCE = 0.45


def parse_image(file_path: str) -> Dict[str, Any]:
    """Image parser with preprocessing and quality-gated VLM retry."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    raw = Path(file_path).read_bytes()
    suffix = Path(file_path).suffix.lower().lstrip(".")
    source_mime = "image/png" if suffix == "png" else "image/jpeg"
    process_hint = Path(file_path).stem.replace("_", " ").replace("-", " ").strip()

    # Pass 1 — gentle preprocessing
    img_bytes, mime = _prepare_image(raw, source_mime=source_mime, profile="gentle")
    img_bytes, mime = _cap_image_bytes(img_bytes, source_mime=mime)
    vlm = _extract_from_images(
        [img_bytes],
        image_mime=mime,
        process_name_hint=process_hint or None,
    )

    confidence = float(vlm.get("_confidence") or 0.0)
    nodes = vlm.get("nodes") or []
    edges = vlm.get("edges") or []

    # Pass 2 — aggressive preprocessing if weak
    if confidence < RETRY_CONFIDENCE or len(nodes) < 2:
        logger.info("Image first-pass weak (conf=%.2f nodes=%d); retrying", confidence, len(nodes))
        retry_bytes, retry_mime = _prepare_image(raw, source_mime=source_mime, profile="aggressive")
        retry_bytes, retry_mime = _cap_image_bytes(retry_bytes, source_mime=retry_mime)
        try:
            retry = _extract_from_images(
                [retry_bytes],
                image_mime=retry_mime,
                process_name_hint=process_hint or None,
            )
        except VlmExtractionFailed as exc:
            logger.warning("Image VLM retry failed; keeping pass-1 result: %s", exc)
            retry = None
        if retry is not None:
            retry_conf = float(retry.get("_confidence") or 0.0)
            retry_nodes = retry.get("nodes") or []
            if (retry_conf, len(retry_nodes)) > (confidence, len(nodes)):
                vlm, nodes, edges, confidence = retry, retry_nodes, retry.get("edges") or [], retry_conf

    return {
        "source": "image",
        "process_name": vlm.get("process_name") or process_hint or "",
        "swimlanes": vlm.get("swimlanes") or [],
        "nodes": nodes,
        "edges": edges,
        "unclear": vlm.get("unclear") or [],
        "confidence": confidence,
        "summary": f"Image (VLM): {len(nodes)} nodes, {len(edges)} flows, confidence={confidence:.2f}",
    }


def _prepare_image(raw: bytes, *, source_mime: str, profile: str) -> Tuple[bytes, str]:
    """Apply preprocessing. Returns (bytes, mime)."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    try:
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception:
        logger.exception("Could not open image for preprocessing")
        return raw, source_mime

    def _safe(step_name: str, fn):
        nonlocal img
        try:
            img = fn(img)
        except Exception as exc:
            logger.debug("Image preprocess step %r skipped: %s", step_name, exc)

    _safe("exif_transpose", ImageOps.exif_transpose)

    # Flatten transparency on white
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        bg = Image.new("RGB", img.size, (255, 255, 255))
        try:
            bg.paste(img.convert("RGBA"), mask=img.convert("RGBA").split()[-1])
        except Exception:
            bg.paste(img.convert("RGB"))
        img = bg
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Downscale very large images
    long_edge = max(img.size)
    if long_edge > MAX_EDGE_PX:
        scale = MAX_EDGE_PX / float(long_edge)
        new_size = (max(1, int(img.size[0] * scale)), max(1, int(img.size[1] * scale)))
        img = img.resize(new_size, Image.LANCZOS)

    if profile == "gentle":
        _safe("autocontrast", lambda i: ImageOps.autocontrast(i, cutoff=1))
        _safe("sharpness_1.15", lambda i: ImageEnhance.Sharpness(i).enhance(1.15))
    elif profile == "aggressive":
        _safe("autocontrast", lambda i: ImageOps.autocontrast(i, cutoff=3))
        _safe("contrast_1.25", lambda i: ImageEnhance.Contrast(i).enhance(1.25))
        _safe("sharpness_1.6", lambda i: ImageEnhance.Sharpness(i).enhance(1.6))
        _safe("median_filter", lambda i: i.filter(ImageFilter.MedianFilter(size=3)))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92, optimize=True)
    return buf.getvalue(), "image/jpeg"


# ===========================================================================
# BPMN Parser
# ===========================================================================

_BPMN_TYPE_MAP: Dict[str, str] = {
    "startEvent": "start", "endEvent": "end",
    "intermediateThrowEvent": "task", "intermediateCatchEvent": "task",
    "boundaryEvent": "task", "implicitThrowEvent": "task",
    "task": "task", "userTask": "task", "serviceTask": "task",
    "scriptTask": "task", "sendTask": "task", "receiveTask": "task",
    "manualTask": "task", "businessRuleTask": "task",
    "callActivity": "subprocess", "subProcess": "subprocess",
    "transaction": "subprocess", "adHocSubProcess": "subprocess",
    "exclusiveGateway": "decision", "inclusiveGateway": "decision",
    "parallelGateway": "decision", "eventBasedGateway": "decision",
    "complexGateway": "decision",
    "dataObject": "data", "dataStoreReference": "data", "dataObjectReference": "data",
}


def parse_bpmn(file_path: str) -> Dict[str, Any]:
    """Deterministic BPMN 2.0 XML parser. No LLM needed."""
    from lxml import etree

    raw = Path(file_path).read_bytes()
    root = etree.fromstring(
        raw,
        parser=etree.XMLParser(
            resolve_entities=False, no_network=True, load_dtd=False, huge_tree=False,
        ),
    )

    # Build lane lookup
    lane_lookup: Dict[str, str] = {}
    swimlanes: List[str] = []
    for lane_elem in root.iter():
        if not isinstance(lane_elem.tag, str):
            continue
        local = lane_elem.tag.split("}", 1)[1] if "}" in lane_elem.tag else lane_elem.tag
        if local != "lane":
            continue
        lane_name = (lane_elem.get("name") or lane_elem.get("id") or "").strip()
        if lane_name and lane_name not in swimlanes:
            swimlanes.append(lane_name)
        for ref in lane_elem.iter():
            if not isinstance(ref.tag, str):
                continue
            ref_local = ref.tag.split("}", 1)[1] if "}" in ref.tag else ref.tag
            if ref_local == "flowNodeRef" and ref.text:
                lane_lookup[ref.text.strip()] = lane_name

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    process_name = ""

    for elem in root.iter():
        if not isinstance(elem.tag, str):
            continue
        local = elem.tag.split("}", 1)[1] if "}" in elem.tag else elem.tag

        # Grab process name
        if local == "process" and not process_name:
            process_name = (elem.get("name") or "").strip()

        if local == "sequenceFlow":
            edge = {
                "source": elem.get("sourceRef") or "",
                "target": elem.get("targetRef") or "",
                "label": (elem.get("name") or "").strip(),
            }
            if edge["source"] and edge["target"]:
                edges.append(edge)
            continue

        if local == "messageFlow":
            edge = {
                "source": elem.get("sourceRef") or "",
                "target": elem.get("targetRef") or "",
                "label": (elem.get("name") or "message").strip(),
            }
            if edge["source"] and edge["target"]:
                edges.append(edge)
            continue

        ntype = _BPMN_TYPE_MAP.get(local)
        if not ntype:
            continue

        node_id = elem.get("id")
        if not node_id:
            continue

        name = (elem.get("name") or "").strip() or node_id
        lane = lane_lookup.get(node_id)
        node: Dict[str, Any] = {
            "id": node_id,
            "name": name,
            "label": name,
            "type": ntype,
            "swimlane": lane,
            "decision_point": ntype == "decision",
        }
        nodes.append(node)

    return {
        "source": "bpmn",
        "process_name": process_name,
        "swimlanes": swimlanes,
        "nodes": nodes,
        "edges": edges,
        "unclear": [],
        "confidence": 0.95 if nodes else 0.0,
        "summary": f"BPMN: {len(nodes)} nodes, {len(edges)} flows, {len(swimlanes)} lanes",
    }


# ===========================================================================
# Visio (.vsdx) Parser
# ===========================================================================


def parse_vsdx(file_path: str) -> Dict[str, Any]:
    """Parse Visio .vsdx files by extracting XML from the zip archive."""
    import zipfile
    from lxml import etree

    path = Path(file_path)
    if not zipfile.is_zipfile(path):
        raise ValueError(f"Not a valid .vsdx file: {path.name}")

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    swimlanes: List[str] = []
    process_name = path.stem.replace("_", " ").replace("-", " ").strip()

    NS = {
        "v": "http://schemas.microsoft.com/office/visio/2012/main",
    }

    with zipfile.ZipFile(path) as zf:
        # Find page XML files
        page_files = [n for n in zf.namelist() if n.startswith("visio/pages/page") and n.endswith(".xml")]
        if not page_files:
            page_files = [n for n in zf.namelist() if "pages/page" in n.lower() and n.endswith(".xml")]

        shape_map: Dict[str, Dict[str, Any]] = {}
        connects: List[Tuple[str, str, str]] = []  # (connector_id, from_id, to_id)

        for pf in page_files:
            try:
                xml_data = zf.read(pf)
                page_root = etree.fromstring(xml_data)
            except Exception:
                continue

            for shape in page_root.iter("{http://schemas.microsoft.com/office/visio/2012/main}Shape"):
                shape_id = shape.get("ID") or ""
                name_text = shape.get("NameU") or shape.get("Name") or ""
                # Try to get text content
                text_elem = shape.find(".//{http://schemas.microsoft.com/office/visio/2012/main}Text")
                text = ""
                if text_elem is not None:
                    text = "".join(text_elem.itertext()).strip()

                shape_type = (shape.get("Type") or "").lower()
                master = shape.get("Master") or ""

                shape_map[shape_id] = {
                    "id": shape_id,
                    "name": text or name_text,
                    "shape_type": shape_type,
                    "master": master,
                }

            # Find connectors
            for connect in page_root.iter("{http://schemas.microsoft.com/office/visio/2012/main}Connect"):
                from_sheet = connect.get("FromSheet") or ""
                to_sheet = connect.get("ToSheet") or ""
                from_cell = connect.get("FromCell") or ""
                if from_sheet and to_sheet:
                    connects.append((from_sheet, to_sheet, from_cell))

        # Classify shapes into nodes vs connectors
        connector_ids: set = set()
        connect_from_sheets = {c[0] for c in connects}
        for sid, sdata in shape_map.items():
            if sid in connect_from_sheets:
                connector_ids.add(sid)

        # Build nodes from non-connector shapes that have text
        node_idx = 0
        for sid, sdata in shape_map.items():
            if sid in connector_ids:
                continue
            name = sdata["name"]
            if not name:
                continue
            node_idx += 1
            nodes.append({
                "id": f"v_{sid}",
                "name": name,
                "label": name,
                "type": "task",
                "swimlane": None,
                "decision_point": False,
            })

        # Build edges from connect pairs
        # Group connects by connector: connector_id → list of connected shapes
        connector_targets: Dict[str, List[str]] = {}
        for from_sheet, to_sheet, from_cell in connects:
            connector_targets.setdefault(from_sheet, []).append(to_sheet)

        for conn_id, targets in connector_targets.items():
            if len(targets) >= 2:
                # First target is source, second is target (Visio convention)
                src = f"v_{targets[0]}"
                tgt = f"v_{targets[1]}"
                conn_label = shape_map.get(conn_id, {}).get("name", "")
                edges.append({
                    "source": src,
                    "target": tgt,
                    "label": conn_label,
                })

    # Filter edges to only reference existing node IDs
    node_ids = {n["id"] for n in nodes}
    edges = [e for e in edges if e["source"] in node_ids and e["target"] in node_ids]

    confidence = 0.7 if nodes else 0.0
    return {
        "source": "vsdx",
        "process_name": process_name,
        "swimlanes": swimlanes,
        "nodes": nodes,
        "edges": edges,
        "unclear": [],
        "confidence": confidence,
        "summary": f"Visio: {len(nodes)} nodes, {len(edges)} flows",
    }


# ===========================================================================
# Celonis Parser (CSV / XLSX / JSON event logs)
# ===========================================================================


# Column-name candidates for CSV/XLSX event logs. Exact matches win first, then
# substring (see _find_column). Broadened to cover XES-style ("concept:name",
# "org:resource") and Celonis ("_case_key") exports that the narrow original
# lists missed — a too-narrow set silently picked the wrong column or none.
_CELONIS_ACTIVITY_CANDIDATES = [
    "activity", "event", "action", "step", "task",
    "concept:name", "activity_name", "step_name",
]
_CELONIS_CASE_CANDIDATES = [
    "case_id", "case", "caseid", "trace", "process_id",
    "case_key", "_case_key",
]
_CELONIS_RESOURCE_CANDIDATES = [
    "resource", "user", "actor", "role", "department",
    "performer", "org:resource",
]


def parse_celonis(file_path: str) -> Dict[str, Any]:
    """Parse process-mining event log files into a process map."""
    path = Path(file_path)
    ext = path.suffix.lower()

    # A .json upload routed here is often NOT an event log at all but an
    # already-built process map ({nodes, edges}) exported from another tool or
    # a prior session. Try that first — otherwise it falls through the event-log
    # detection (which finds no 'activity' rows) and dies with "no events found".
    # Mirrors the OLD celonis_parser._try_parse_blueprint_json.
    if ext == ".json":
        bp = _try_parse_blueprint_json(path)
        if bp is not None:
            return bp

    if ext == ".csv":
        events = _load_csv_events(path)
    elif ext in (".xlsx", ".xls"):
        events = _load_xlsx_events(path)
    elif ext == ".json":
        events = _load_json_events(path)
    else:
        raise ValueError(f"Unsupported celonis file type: {ext}")

    if not events:
        return {
            "source": "celonis",
            "process_name": path.stem.replace("_", " "),
            "swimlanes": [],
            "nodes": [], "edges": [],
            "unclear": ["No events found in file"],
            "confidence": 0.0,
            "summary": "Celonis: no events found",
        }

    # Build process map from event sequences
    nodes, edges, swimlanes = _events_to_process_map(events)
    process_name = path.stem.replace("_", " ").replace("-", " ").strip()

    return {
        "source": "celonis",
        "process_name": process_name,
        "swimlanes": swimlanes,
        "nodes": nodes,
        "edges": edges,
        "unclear": [],
        "confidence": 0.8 if nodes else 0.0,
        "summary": f"Celonis: {len(events)} events → {len(nodes)} nodes, {len(edges)} flows",
    }


def _load_csv_events(path: Path) -> List[Dict[str, Any]]:
    """Load events from CSV with auto-detected columns."""
    import csv

    events: List[Dict[str, Any]] = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return []
        # Auto-detect activity column
        activity_col = _find_column(reader.fieldnames, _CELONIS_ACTIVITY_CANDIDATES)
        case_col = _find_column(reader.fieldnames, _CELONIS_CASE_CANDIDATES)
        resource_col = _find_column(reader.fieldnames, _CELONIS_RESOURCE_CANDIDATES)

        for row in reader:
            activity = (row.get(activity_col) or "").strip() if activity_col else ""
            if not activity:
                continue
            events.append({
                "activity": activity,
                "case_id": (row.get(case_col) or "").strip() if case_col else "",
                "resource": (row.get(resource_col) or "").strip() if resource_col else "",
            })
    return events


def _load_xlsx_events(path: Path) -> List[Dict[str, Any]]:
    """Load events from Excel."""
    try:
        import openpyxl
    except ImportError:
        logger.warning("openpyxl not available for xlsx parsing")
        return []

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    if not ws:
        return []

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []

    headers = [str(c or "").strip().lower() for c in rows[0]]
    activity_col = _find_column_idx(headers, _CELONIS_ACTIVITY_CANDIDATES)
    case_col = _find_column_idx(headers, _CELONIS_CASE_CANDIDATES)
    resource_col = _find_column_idx(headers, _CELONIS_RESOURCE_CANDIDATES)

    events: List[Dict[str, Any]] = []
    for row in rows[1:]:
        activity = str(row[activity_col] or "").strip() if activity_col is not None else ""
        if not activity:
            continue
        events.append({
            "activity": activity,
            "case_id": str(row[case_col] or "").strip() if case_col is not None else "",
            "resource": str(row[resource_col] or "").strip() if resource_col is not None else "",
        })
    return events


# Activity/case/resource key aliases for JSON event logs. Kept broad to match
# the OLD pandas parser's alias sets (it accepted XES-style "concept:name",
# "_case_key", etc.) — a too-narrow set was the JSON "no events found" cause.
_JSON_ACTIVITY_KEYS = (
    "activity", "event", "action", "step", "task", "name",
    "concept:name", "activity_name", "step_name", "_activity",
)
_JSON_CASE_KEYS = (
    "case_id", "case", "caseid", "trace_id", "trace", "process_id",
    "_case_key", "case_key",
)
_JSON_RESOURCE_KEYS = (
    "resource", "user", "actor", "role", "performer", "department",
    "org:resource",
)


def _event_from_item(
    item: Dict[str, Any], *, case_id_hint: str = ""
) -> Optional[Dict[str, Any]]:
    """Extract a single event dict from a JSON object, or None if no activity.

    Case-insensitive key matching so "Activity"/"CASE_ID"/"Concept:Name" all
    resolve. ``case_id_hint`` supplies the enclosing trace's id when events are
    nested under a trace object that carries the case id at its own level.
    """
    lc = {str(k).lower(): k for k in item.keys()}

    def _pick(keys: Sequence[str]) -> str:
        for cand in keys:
            orig = lc.get(cand)
            if orig is not None and item.get(orig) not in (None, ""):
                return str(item[orig]).strip()
        return ""

    activity = _pick(_JSON_ACTIVITY_KEYS)
    if not activity:
        return None
    case_id = _pick(_JSON_CASE_KEYS) or case_id_hint
    resource = _pick(_JSON_RESOURCE_KEYS)
    return {"activity": activity, "case_id": case_id, "resource": resource}


def _load_json_events(path: Path) -> List[Dict[str, Any]]:
    """Load events from JSON.

    Supports: a flat array of event objects; a {wrapper: [...]} object using
    any of several common keys; and trace-grouped logs where each trace holds
    its own list of events (the shape Celonis/XES exports use most). The
    trace-grouped shape was the migration's "no events found" failure: the old
    loader grabbed the ``traces`` list then looked for an ``activity`` key on
    each *trace* object (which has none) and returned empty.
    """
    data = json.loads(path.read_text(encoding="utf-8"))

    # Unwrap a top-level object to the list that holds the records.
    if isinstance(data, dict):
        for key in ("events", "traces", "cases", "data", "records", "log", "rows"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            # Single event object.
            data = [data]
    if not isinstance(data, list):
        return []

    events: List[Dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue

        # Trace-grouped: this object is a trace carrying nested events. Pull the
        # trace's own case id and flatten its events with that id.
        nested = None
        nested_key = None
        for key in ("events", "trace", "activities", "steps"):
            for orig in item.keys():
                if str(orig).lower() == key and isinstance(item[orig], list):
                    nested = item[orig]
                    nested_key = orig
                    break
            if nested is not None:
                break

        if nested is not None:
            # Case id from the trace level (if any) propagates to children.
            trace_lc = {str(k).lower(): k for k in item.keys()}
            trace_case = ""
            for cand in _JSON_CASE_KEYS:
                orig = trace_lc.get(cand)
                if orig is not None and orig != nested_key and item.get(orig) not in (None, ""):
                    trace_case = str(item[orig]).strip()
                    break
            for sub in nested:
                if isinstance(sub, dict):
                    evt = _event_from_item(sub, case_id_hint=trace_case)
                    if evt:
                        events.append(evt)
                elif isinstance(sub, str) and sub.strip():
                    # Bare activity name in a trace's step list.
                    events.append({
                        "activity": sub.strip(),
                        "case_id": trace_case,
                        "resource": "",
                    })
            continue

        evt = _event_from_item(item)
        if evt:
            events.append(evt)
    return events


def _try_parse_blueprint_json(path: Path) -> Optional[Dict[str, Any]]:
    """Pass through a JSON file that is already a process map ({nodes, edges}).

    Returns a normalised parser-output dict, or None if the JSON isn't a
    blueprint (caller then falls through to event-log parsing). Mirrors the OLD
    celonis_parser._try_parse_blueprint_json.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return None

    candidates: List[Dict[str, Any]] = []
    if isinstance(data, dict):
        if isinstance(data.get("nodes"), list):
            candidates.append(data)
        for key in ("current_blueprint", "blueprint", "process", "data"):
            inner = data.get(key)
            if isinstance(inner, dict) and isinstance(inner.get("nodes"), list):
                candidates.append(inner)

    for cand in candidates:
        nodes_in = cand.get("nodes") or []
        edges_in = cand.get("edges") or []
        nodes = [n for n in nodes_in if isinstance(n, dict) and n.get("id")]
        if not nodes:
            continue
        edges = [
            e for e in edges_in
            if isinstance(e, dict) and e.get("source") and e.get("target")
        ]
        swimlanes: List[str] = []
        for n in nodes:
            lane = n.get("swimlane")
            if lane and lane not in swimlanes:
                swimlanes.append(lane)
        return {
            "source": "celonis",
            "process_name": cand.get("name") or cand.get("process_name") or path.stem,
            "swimlanes": swimlanes,
            "nodes": nodes,
            "edges": edges,
            "unclear": [],
            "confidence": 0.9 if nodes else 0.0,
            "summary": f"JSON blueprint: {len(nodes)} nodes, {len(edges)} edges",
        }
    return None


def _find_column(fieldnames: List[str], candidates: List[str]) -> Optional[str]:
    """Find a column name matching one of the candidates (case-insensitive)."""
    for fn in fieldnames:
        if fn.lower().strip() in candidates:
            return fn
    # Partial match
    for fn in fieldnames:
        for c in candidates:
            if c in fn.lower():
                return fn
    return fieldnames[0] if fieldnames else None


def _find_column_idx(headers: List[str], candidates: List[str]) -> Optional[int]:
    """Find column index matching candidates."""
    for i, h in enumerate(headers):
        if h in candidates:
            return i
    for i, h in enumerate(headers):
        for c in candidates:
            if c in h:
                return i
    return None


def _events_to_process_map(
    events: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Convert event log into nodes + edges + swimlanes."""
    # Group by case to find activity sequences
    cases: Dict[str, List[str]] = {}
    for evt in events:
        case_id = evt.get("case_id") or "default"
        cases.setdefault(case_id, []).append(evt["activity"])

    # Count transitions
    transitions: Counter = Counter()
    for activities in cases.values():
        for i in range(len(activities) - 1):
            transitions[(activities[i], activities[i + 1])] += 1

    # Unique activities → nodes
    activity_set: Dict[str, int] = {}
    for evt in events:
        activity_set[evt["activity"]] = activity_set.get(evt["activity"], 0) + 1

    nodes: List[Dict[str, Any]] = []
    for i, (act, count) in enumerate(sorted(activity_set.items(), key=lambda x: -x[1])):
        nodes.append({
            "id": f"step_{i+1:03d}",
            "name": act,
            "label": act,
            "type": "task",
            "swimlane": None,
            "decision_point": False,
        })

    # Build ID lookup
    name_to_id = {n["name"]: n["id"] for n in nodes}

    # Edges from transitions
    edges: List[Dict[str, Any]] = []
    for (src, tgt), count in transitions.most_common():
        src_id = name_to_id.get(src)
        tgt_id = name_to_id.get(tgt)
        if src_id and tgt_id:
            edges.append({
                "source": src_id,
                "target": tgt_id,
                "label": f"{count}x" if count > 1 else "",
            })

    # Swimlanes from resources
    resources = set()
    for evt in events:
        r = evt.get("resource", "").strip()
        if r:
            resources.add(r)
    swimlanes = sorted(resources)[:20]

    # Assign swimlanes based on most common resource per activity
    if swimlanes:
        activity_resources: Dict[str, Counter] = {}
        for evt in events:
            act = evt["activity"]
            r = evt.get("resource", "").strip()
            if r:
                activity_resources.setdefault(act, Counter())[r] += 1
        for node in nodes:
            counts = activity_resources.get(node["name"])
            if counts:
                node["swimlane"] = counts.most_common(1)[0][0]

    return nodes, edges, swimlanes


# ===========================================================================
# Parser Registry + Runner
# ===========================================================================

_PARSER_MAP: Dict[str, Any] = {
    "pdf": parse_pdf,
    "image": parse_image,
    "bpmn": parse_bpmn,
    "vsdx": parse_vsdx,
    "celonis_csv": parse_celonis,
    "celonis_xlsx": parse_celonis,
    "celonis_json": parse_celonis,
}


def supported_doc_types() -> tuple:
    return tuple(sorted(_PARSER_MAP.keys()))


def parse(doc_type: str, file_path: str) -> ExtractionResult:
    """Dispatch to the parser for doc_type and return a typed ExtractionResult.

    Raises ValueError for an unknown doc_type.
    """
    parser_fn = _PARSER_MAP.get(doc_type)
    if parser_fn is None:
        raise ValueError(
            f"Unsupported doc_type: {doc_type!r}. Known: {supported_doc_types()}"
        )
    raw = parser_fn(file_path)
    if raw is None:
        raise ValueError(f"Parser for {doc_type!r} returned None")
    return normalize_parser_output(raw)


# ===========================================================================
# Parse Job Runner
# ===========================================================================

PARSER_TIMEOUT_SECONDS = 120
PARSER_MAX_ATTEMPTS = 5

# Base and cap (seconds) for exponential retry backoff on transient parse
# failures. attempt 1 -> 2s, 2 -> 4s, 3 -> 8s, 4 -> 16s, then capped.
PARSER_RETRY_BACKOFF_BASE_SECONDS = 2
PARSER_RETRY_BACKOFF_CAP_SECONDS = 300


def _parse_retry_delay_seconds(attempts: int) -> int:
    """Exponential backoff delay for the next retry, given attempts so far.

    ``attempts`` is the count already consumed (claim_next_parse_job increments
    it before running), so the first requeue (attempts=1) waits BASE seconds.
    """
    exp = max(0, attempts - 1)
    return min(
        PARSER_RETRY_BACKOFF_BASE_SECONDS * (2 ** exp),
        PARSER_RETRY_BACKOFF_CAP_SECONDS,
    )

# TODO(parity): the OLD backend isolated each parse in a spawned subprocess
# (services/upload_pipeline/parser_subprocess.py) for a hard, force-killable
# timeout, and verified upload magic bytes (contracts.verify_magic) before
# dispatching to a parser. Both are intentionally out of scope for this pass
# (too invasive) — here we use a ThreadPoolExecutor wall-clock budget instead,
# and rely on doc_type classification rather than magic-byte sniffing.


def _parse_with_timeout(doc_type: str, file_path: str) -> "ExtractionResult":
    """Run ``parse`` with a wall-clock budget of PARSER_TIMEOUT_SECONDS.

    Raises ParserTimeout if the budget is exceeded. The underlying parse
    continues in its worker thread (Python threads can't be force-killed),
    but the caller stops waiting and can requeue the job.
    """
    import concurrent.futures

    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = executor.submit(parse, doc_type, file_path)
    try:
        return future.result(timeout=PARSER_TIMEOUT_SECONDS)
    except concurrent.futures.TimeoutError as exc:
        raise ParserTimeout(
            f"parse for {doc_type!r} exceeded {PARSER_TIMEOUT_SECONDS}s"
        ) from exc
    finally:
        # Don't block on the (possibly still-running) parse thread.
        executor.shutdown(wait=False)


def run_parse_job(parse_job) -> None:
    """Process a single ParseJob: download blob → parse → update document.

    The job must already be claimed (status="in_progress", attempts incremented)
    by ``parse_worker.claim_next_parse_job`` before this is called — claiming is
    an atomic DB operation so concurrent workers/threads never grab the same job.
    This function only does the work and writes the terminal outcome.
    Updates ParseJob and UploadedDocument status in-place.
    """
    from planner.services.upload_service import download_for_parsing

    doc = parse_job.document
    if not doc:
        parse_job.status = "failed"
        parse_job.last_error = "No document linked to parse job"
        parse_job.last_error_kind = "permanent"
        parse_job.save(update_fields=["status", "last_error", "last_error_kind", "updated_at"])
        logger.error("parse_job_failed job_id=%s reason=missing_document", parse_job.id)
        return

    logger.info(
        "parse_started job_id=%s document_id=%s session_id=%s doc_type=%s attempt=%d",
        parse_job.id, doc.id, parse_job.session_id, doc.doc_type, parse_job.attempts,
    )
    doc.status = "parsing"
    doc.save(update_fields=["status", "updated_at"])

    local_path = None
    try:
        # Download blob to temp file
        local_path = download_for_parsing(doc.file_path)

        # Parse with a hard wall-clock budget. A timed-out Python thread cannot
        # be force-killed (unlike the source's subprocess isolation), so the
        # orphaned parse finishes in the background; we just stop waiting on it
        # and mark the job transient-failed so it can be retried.
        result = _parse_with_timeout(doc.doc_type, str(local_path))
        extracted = result.to_storage_dict()

        # Compute structural confidence
        nodes = extracted.get("nodes") or []
        edges = extracted.get("edges") or []
        structural = _structural_confidence(extracted)
        parser_conf = extracted.get("confidence")
        if isinstance(parser_conf, (int, float)):
            extracted["confidence"] = round(min(float(parser_conf), structural), 3)
        else:
            extracted["confidence"] = structural

        # Success
        doc.extracted = extracted
        doc.status = "parsed"
        doc.parsed_at = dj_timezone.now()
        doc.save(update_fields=["extracted", "status", "parsed_at", "updated_at"])

        parse_job.status = "done"
        parse_job.save(update_fields=["status", "updated_at"])

        logger.info(
            "parse_complete doc_id=%s doc_type=%s nodes=%d edges=%d confidence=%.2f",
            doc.id, doc.doc_type, len(nodes), len(edges), extracted["confidence"],
        )

    except FileNotFoundError as exc:
        # Blob not yet available — treat as transient (matches the OLD
        # parser_runner's FileNotAvailable handling). A blob can be missing
        # because cloud sync hasn't hydrated it yet or an eventually-consistent
        # write hasn't landed, so retry until attempts are exhausted rather than
        # hard-failing on the first miss.
        if parse_job.attempts >= PARSER_MAX_ATTEMPTS:
            _fail_parse_job(parse_job, doc, str(exc), "permanent")
        else:
            _requeue_parse_job(parse_job, doc, str(exc))

    except ParserTimeout as exc:
        # Parse exceeded the wall-clock budget — transient, retry until exhausted
        if parse_job.attempts >= PARSER_MAX_ATTEMPTS:
            _fail_parse_job(parse_job, doc, str(exc), "permanent")
        else:
            _requeue_parse_job(parse_job, doc, str(exc))

    except VlmExtractionFailed as exc:
        # VLM failure — may be transient
        if parse_job.attempts >= PARSER_MAX_ATTEMPTS:
            _fail_parse_job(parse_job, doc, str(exc), "permanent")
        else:
            _requeue_parse_job(parse_job, doc, str(exc))

    except Exception as exc:
        # Generic error
        if parse_job.attempts >= PARSER_MAX_ATTEMPTS:
            _fail_parse_job(parse_job, doc, f"{type(exc).__name__}: {exc}", "permanent")
        else:
            _requeue_parse_job(parse_job, doc, f"{type(exc).__name__}: {exc}")

    finally:
        if local_path:
            try:
                local_path.unlink(missing_ok=True)
            except OSError:
                logger.debug(
                    "parse_tempfile_cleanup_failed job_id=%s document_id=%s",
                    parse_job.id, doc.id, exc_info=True,
                )


def _has_prior_extraction(doc) -> bool:
    """True if the doc already carries a usable extraction from an earlier parse.

    Guards against a later transient failure (e.g. a duplicate re-parse whose
    tempfile was cleaned up) flipping a perfectly-good doc to 'failed'/'queued'
    and breaking /synthesize even though the data is fine. Mirrors the OLD
    parser_runner._finalize_failure has_prior_extraction check.
    """
    return isinstance(doc.extracted, dict) and bool(doc.extracted.get("nodes"))


def _fail_parse_job(parse_job, doc, error: str, kind: str) -> None:
    """Mark parse job as failed; preserve a prior good extraction on the doc."""
    parse_job.status = "failed"
    parse_job.last_error = error[:2000]
    parse_job.last_error_kind = kind
    parse_job.save(update_fields=["status", "last_error", "last_error_kind", "updated_at"])

    if _has_prior_extraction(doc):
        # Keep the user-facing doc on its prior good extraction; the parse_jobs
        # row carries the error for the audit trail.
        logger.warning(
            "parse_failed_kept_prior doc_id=%s error=%s", doc.id, error[:200]
        )
        return

    doc.status = "failed"
    doc.parse_error = error[:2000]
    doc.save(update_fields=["status", "parse_error", "updated_at"])
    logger.warning("parse_failed doc_id=%s error=%s", doc.id, error[:200])


def _requeue_parse_job(parse_job, doc, error: str) -> None:
    """Requeue parse job for retry; preserve a prior good extraction on the doc."""
    parse_job.status = "pending"
    parse_job.last_error = error[:2000]
    parse_job.last_error_kind = "transient"
    # Defer the next claim so the drain loop doesn't burn every attempt in
    # milliseconds; claim_next_parse_job skips jobs whose next_retry_at is future.
    parse_job.next_retry_at = dj_timezone.now() + timedelta(
        seconds=_parse_retry_delay_seconds(parse_job.attempts)
    )
    parse_job.save(update_fields=[
        "status", "last_error", "last_error_kind", "next_retry_at", "updated_at"
    ])

    if _has_prior_extraction(doc):
        # Don't flip a doc that already parsed cleanly back to 'queued' on a
        # transient retry; leave it 'parsed' so the synthesizer can still use it.
        logger.info(
            "parse_requeued_kept_prior doc_id=%s attempts=%d error=%s",
            doc.id, parse_job.attempts, error[:200],
        )
        return

    doc.status = "queued"
    doc.parse_error = error[:2000]
    doc.save(update_fields=["status", "parse_error", "updated_at"])
    logger.info("parse_requeued doc_id=%s attempts=%d error=%s", doc.id, parse_job.attempts, error[:200])


def _structural_confidence(extracted: Dict[str, Any]) -> float:
    """Score blueprint quality from structural signals."""
    nodes = extracted.get("nodes") or []
    edges = extracted.get("edges") or []

    if not nodes:
        return 0.0

    score = 0.0
    # Node count contributes up to 0.4
    score += min(0.4, len(nodes) / 15.0 * 0.4)
    # Edge count contributes up to 0.3
    if nodes:
        edge_ratio = len(edges) / len(nodes)
        score += min(0.3, edge_ratio * 0.3)
    # Having start/end nodes
    types = {(n.get("type") or "").lower() for n in nodes}
    if "start" in types:
        score += 0.1
    if "end" in types:
        score += 0.1
    # Having swimlanes
    if any(n.get("swimlane") for n in nodes):
        score += 0.1

    return min(1.0, score)
