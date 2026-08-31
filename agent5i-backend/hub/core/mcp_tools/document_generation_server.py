"""
MCP server for generating common document formats under static/users/{user_id}.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

try:
    from docx import Document

    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

load_dotenv()

mcp = FastMCP("DocumentGeneration")

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
STATIC_ROOT = BASE_DIR / "static"
USERS_ROOT = STATIC_ROOT / "users"
USERS_ROOT.mkdir(parents=True, exist_ok=True)


def resolve_path(file_path: str, user_id: str) -> Path:
    """
    Resolve a file path inside static/users/{user_id}/ with traversal protection.
    """
    if not user_id:
        raise ValueError("User context missing for file operation")

    user_root = USERS_ROOT / str(user_id)
    user_root.mkdir(parents=True, exist_ok=True)

    for prefix in ("sandbox:", "file://"):
        if file_path.startswith(prefix):
            file_path = file_path[len(prefix) :]

    file_path = file_path.strip()

    user_prefix = f"static/users/{user_id}/"
    static_prefix = "static/"
    if file_path.startswith(user_prefix):
        file_path = file_path[len(user_prefix) :]
    elif file_path.startswith(static_prefix):
        file_path = file_path[len(static_prefix) :]

    resolved = (user_root / Path(file_path)).resolve()
    if not str(resolved).startswith(str(user_root.resolve())):
        raise ValueError("Access denied: path resolves outside user directory.")
    return resolved


@mcp.tool()
async def list_supported_document_formats() -> Dict[str, Any]:
    """
    List supported output formats for this document generation MCP server.
    """
    return {
        "success": True,
        "formats": {
            "txt": True,
            "md": True,
            "html": True,
            "json": True,
            "csv": True,
            "docx": DOCX_AVAILABLE,
            "pdf": PDF_AVAILABLE,
        },
        "notes": {
            "docx": "Requires python-docx package.",
            "pdf": "Requires reportlab package.",
        },
    }


@mcp.tool()
async def generate_text_document(
    file_path: str,
    user_id: str,
    content: str,
    encoding: str = "utf-8",
) -> Dict[str, Any]:
    """
    Generate a plain text document.
    """
    try:
        path = resolve_path(file_path, user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding=encoding)
        return {
            "success": True,
            "message": "Text document generated successfully.",
            "file_path": str(path),
            "character_count": len(content),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
async def generate_markdown_document(
    file_path: str,
    user_id: str,
    content: str,
    title: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Generate a markdown document with optional title heading.
    """
    try:
        markdown = f"# {title}\n\n{content}" if title else content
        path = resolve_path(file_path, user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(markdown, encoding="utf-8")
        return {
            "success": True,
            "message": "Markdown document generated successfully.",
            "file_path": str(path),
            "character_count": len(markdown),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
async def generate_html_document(
    file_path: str,
    user_id: str,
    body_html: str,
    title: str = "Generated Document",
) -> Dict[str, Any]:
    """
    Generate an HTML document.
    """
    try:
        html = (
            "<!doctype html>\n"
            "<html>\n"
            "<head>\n"
            f'  <meta charset="utf-8">\n  <title>{title}</title>\n'
            "</head>\n"
            "<body>\n"
            f"{body_html}\n"
            "</body>\n"
            "</html>\n"
        )
        path = resolve_path(file_path, user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        return {
            "success": True,
            "message": "HTML document generated successfully.",
            "file_path": str(path),
            "character_count": len(html),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
async def generate_json_document(
    file_path: str,
    user_id: str,
    data: Any,
    indent: int = 2,
) -> Dict[str, Any]:
    """
    Generate a JSON document from any serializable payload.
    """
    try:
        path = resolve_path(file_path, user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
        return {
            "success": True,
            "message": "JSON document generated successfully.",
            "file_path": str(path),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
async def generate_csv_document(
    file_path: str,
    user_id: str,
    rows: List[Dict[str, Any]],
    delimiter: str = ",",
) -> Dict[str, Any]:
    """
    Generate a CSV document from row dictionaries.
    """
    try:
        path = resolve_path(file_path, user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        if not rows:
            path.write_text("", encoding="utf-8")
            return {
                "success": True,
                "message": "Empty CSV generated successfully.",
                "file_path": str(path),
                "row_count": 0,
            }

        fieldnames = list(rows[0].keys())
        with open(path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=delimiter)
            writer.writeheader()
            writer.writerows(rows)

        return {
            "success": True,
            "message": "CSV document generated successfully.",
            "file_path": str(path),
            "row_count": len(rows),
            "columns": fieldnames,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
async def generate_docx_document(
    file_path: str,
    user_id: str,
    title: str,
    paragraphs: List[str],
) -> Dict[str, Any]:
    """
    Generate a DOCX document using a title and paragraphs.
    """
    if not DOCX_AVAILABLE:
        return {
            "success": False,
            "error": "python-docx is not installed. Install it to enable DOCX generation.",
        }

    try:
        path = resolve_path(file_path, user_id)
        path.parent.mkdir(parents=True, exist_ok=True)

        doc = Document()
        doc.add_heading(title, level=1)
        for paragraph in paragraphs:
            doc.add_paragraph(paragraph)
        doc.save(path)

        return {
            "success": True,
            "message": "DOCX document generated successfully.",
            "file_path": str(path),
            "paragraph_count": len(paragraphs),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@mcp.tool()
async def generate_pdf_document(
    file_path: str,
    user_id: str,
    title: str,
    lines: List[str],
) -> Dict[str, Any]:
    """
    Generate a basic PDF document with a title and text lines.
    """
    if not PDF_AVAILABLE:
        return {
            "success": False,
            "error": "reportlab is not installed. Install it to enable PDF generation.",
        }

    try:
        path = resolve_path(file_path, user_id)
        path.parent.mkdir(parents=True, exist_ok=True)

        pdf = canvas.Canvas(str(path), pagesize=A4)
        width, height = A4

        y = height - 60
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(50, y, title)

        y -= 30
        pdf.setFont("Helvetica", 11)
        for line in lines:
            if y < 60:
                pdf.showPage()
                pdf.setFont("Helvetica", 11)
                y = height - 60
            pdf.drawString(50, y, str(line))
            y -= 16

        pdf.save()

        return {
            "success": True,
            "message": "PDF document generated successfully.",
            "file_path": str(path),
            "line_count": len(lines),
            "page_width": width,
            "page_height": height,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    mcp.run(transport="stdio")
