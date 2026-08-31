#!/usr/bin/env python3
"""
Document text extraction script for the document_processing skill.

Reads a file and extracts text content based on its format.
Supports PDF, DOC/DOCX, CSV/TSV, Excel (xlsx/xlsm/xls), and plain text files.

Usage:
    python extract_text.py <file_path>

Output:
    Extracted text with page/section markers, followed by a summary line
    with page count, character count, and any warnings.
"""

import csv
import io
import json
import subprocess
import sys
from pathlib import Path

# Avoid flooding downstream LLM context on huge spreadsheets/CSVs
MAX_OUTPUT_CHARS = 500_000

def _truncate(text: str, warnings: list) -> str:
    if len(text) <= MAX_OUTPUT_CHARS:
        return text
    warnings.append(
        f"Output truncated to {MAX_OUTPUT_CHARS} characters "
        f"(original length {len(text)})."
    )
    return text[:MAX_OUTPUT_CHARS]


def _extract_pdf(path: Path) -> dict:
    warnings: list = []

    try:
        import fitz  # PyMuPDF

        doc = fitz.open(str(path))
        try:
            pages_out = []
            for i in range(len(doc)):
                page = doc[i]
                text = page.get_text()
                if text and text.strip():
                    pages_out.append(f"--- Page {i + 1} ---\n{text.strip()}")
                else:
                    warnings.append(f"Page {i + 1}: no text extracted (may be scanned/image)")
            full_text = "\n\n".join(pages_out) if pages_out else ""
            return {
                "text": _truncate(full_text, warnings),
                "pages": len(doc),
                "characters": len(full_text),
                "warnings": warnings,
            }
        finally:
            doc.close()
    except ImportError:
        pass
    except Exception as e:
        warnings.append(f"PyMuPDF failed ({e}); trying PyPDF2 if available.")

    try:
        from PyPDF2 import PdfReader
    except ImportError:
        return {
            "error": "PDF extraction needs PyMuPDF (pymupdf) or PyPDF2. "
            "Install with: pip install pymupdf  OR  pip install PyPDF2"
        }

    try:
        reader = PdfReader(str(path))
        pages = []
        fb_warnings = list(warnings)
        for i, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            if text and text.strip():
                pages.append(f"--- Page {i} ---\n{text.strip()}")
            else:
                fb_warnings.append(f"Page {i}: no text extracted (may be scanned/image)")

        full_text = "\n\n".join(pages) if pages else ""
        return {
            "text": _truncate(full_text, fb_warnings),
            "pages": len(reader.pages),
            "characters": len(full_text),
            "warnings": fb_warnings,
        }
    except Exception as e:
        return {"error": f"Failed to read PDF: {e}"}


def _extract_docx(path: Path) -> dict:
    try:
        from docx import Document
    except ImportError:
        return {"error": "python-docx is not installed. Install with: pip install python-docx"}

    try:
        doc = Document(str(path))
        parts = []

        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                if para.style and para.style.name.startswith("Heading"):
                    parts.append(f"\n## {text}")
                else:
                    parts.append(text)

        for i, table in enumerate(doc.tables, 1):
            rows = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows.append(" | ".join(cells))
            if rows:
                parts.append(f"\n--- Table {i} ---")
                parts.extend(rows)

        full_text = "\n".join(parts)
        warnings: list = []
        return {
            "text": _truncate(full_text, warnings),
            "pages": None,
            "characters": len(full_text),
            "warnings": warnings,
        }
    except Exception as e:
        return {"error": f"Failed to read DOCX: {e}"}


def _extract_doc_binary(path: Path) -> dict:
    """Legacy Word .doc (binary). Uses antiword if available on PATH."""
    import shutil

    antiword = shutil.which("antiword")
    if not antiword:
        return {
            "error": "Legacy .doc is not supported without the 'antiword' utility. "
            "Options: install antiword, or save the file as .docx in Word/LibreOffice."
        }
    try:
        proc = subprocess.run(
            [antiword, str(path)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc.returncode != 0:
            return {"error": f"antiword failed (exit {proc.returncode}): {proc.stderr or proc.stdout}"}
        full_text = (proc.stdout or "").strip()
        warnings: list = []
        if not full_text:
            warnings.append("antiword returned empty text.")
        return {
            "text": _truncate(full_text, warnings),
            "pages": None,
            "characters": len(full_text),
            "warnings": warnings,
        }
    except subprocess.TimeoutExpired:
        return {"error": "antiword timed out reading .doc file."}
    except Exception as e:
        return {"error": f"Failed to read .doc: {e}"}


def _extract_xlsx(path: Path) -> dict:
    try:
        import openpyxl
    except ImportError:
        return {"error": "openpyxl is not installed. Install with: pip install openpyxl"}

    warnings: list = []
    parts: list[str] = []
    max_rows_per_sheet = 10_000

    try:
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        try:
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                parts.append(f"\n--- Sheet: {sheet_name} ---\n")
                row_num = 0
                for row in ws.iter_rows(values_only=True):
                    row_num += 1
                    if row_num > max_rows_per_sheet:
                        parts.append(
                            f"... [truncated: more than {max_rows_per_sheet} rows in this sheet] ..."
                        )
                        warnings.append(
                            f"Sheet {sheet_name!r}: truncated after {max_rows_per_sheet} rows."
                        )
                        break
                    cells = ["" if c is None else str(c) for c in row]
                    parts.append("\t".join(cells))
        finally:
            wb.close()

        full_text = "\n".join(parts).strip()
        return {
            "text": _truncate(full_text, warnings),
            "pages": None,
            "characters": len(full_text),
            "warnings": warnings,
        }
    except Exception as e:
        return {"error": f"Failed to read Excel workbook: {e}"}


def _extract_xls(path: Path) -> dict:
    """Excel 97-2003 .xls via pandas (requires xlrd >= 2.0.1 for .xls)."""
    try:
        import pandas as pd
    except ImportError:
        return {"error": "pandas is not installed. Install with: pip install pandas xlrd"}

    warnings: list = []
    parts: list[str] = []
    max_rows = 10_000

    try:
        sheets = pd.read_excel(path, sheet_name=None, engine="xlrd")
    except ImportError as e:
        if "xlrd" in str(e).lower() or "Missing optional dependency" in str(e):
            return {
                "error": "Reading .xls requires xlrd. Install with: pip install xlrd"
            }
        return {"error": f"Failed to read .xls: {e}"}
    except Exception as e:
        return {"error": f"Failed to read .xls: {e}"}

    for sheet_name, df in sheets.items():
        parts.append(f"\n--- Sheet: {sheet_name} ---\n")
        if df.empty:
            parts.append("(empty)")
            continue
        # Header + rows as tab-separated
        headers = [str(h) for h in df.columns.tolist()]
        parts.append("\t".join(headers))
        n = min(len(df), max_rows)
        for i in range(n):
            row = df.iloc[i]
            parts.append("\t".join("" if pd.isna(v) else str(v) for v in row.tolist()))
        if len(df) > max_rows:
            parts.append(
                f"... [truncated: more than {max_rows} data rows in this sheet] ..."
            )
            warnings.append(
                f"Sheet {sheet_name!r}: truncated after {max_rows} data rows."
            )

    full_text = "\n".join(parts).strip()
    return {
        "text": _truncate(full_text, warnings),
        "pages": None,
        "characters": len(full_text),
        "warnings": warnings,
    }


def _detect_encoding(raw: bytes) -> str:
    try:
        import chardet

        det = chardet.detect(raw)
        enc = det.get("encoding") or "utf-8"
        return enc
    except ImportError:
        return "utf-8"


def _extract_csv(path: Path, delimiter: str | None) -> dict:
    warnings: list = []
    raw = path.read_bytes()
    encoding = _detect_encoding(raw)
    try:
        text = raw.decode(encoding, errors="replace")
    except Exception as e:
        return {"error": f"Failed to decode file: {e}"}

    sample = text[: 10_000]
    if delimiter is None:
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = ","

    lines_out: list[str] = []
    row_count = 0
    max_rows = 50_000
    f = io.StringIO(text)
    try:
        reader = csv.reader(f, delimiter=delimiter)
        for row in reader:
            row_count += 1
            if row_count > max_rows:
                warnings.append(f"Truncated after {max_rows} rows.")
                break
            lines_out.append("\t".join(cell.strip() for cell in row))
    except Exception as e:
        return {"error": f"Failed to parse CSV/TSV: {e}"}

    full_text = "\n".join(lines_out)
    if encoding.lower() not in ("utf-8", "ascii"):
        warnings.append(f"Decoded using detected encoding: {encoding}")

    return {
        "text": _truncate(full_text, warnings),
        "pages": None,
        "characters": len(full_text),
        "warnings": warnings,
    }


def _extract_plaintext(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            raw = path.read_bytes()
            enc = _detect_encoding(raw)
            text = raw.decode(enc, errors="replace")
            return {
                "text": _truncate(
                    text,
                    [f"File was not UTF-8; decoded with {enc} (chardet or fallback)."],
                ),
                "pages": None,
                "characters": len(text),
                "warnings": [f"Decoded using: {enc}"],
            }
        except Exception as e:
            return {"error": f"Failed to read file: {e}"}
    except Exception as e:
        return {"error": f"Failed to read file: {e}"}

    ext = path.suffix.lower()
    if ext == ".json":
        try:
            parsed = json.loads(text)
            text = json.dumps(parsed, indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            pass

    warnings: list = []
    return {
        "text": _truncate(text, warnings),
        "pages": None,
        "characters": len(text),
        "warnings": warnings,
    }


def extract_text(file_path: str) -> dict:
    path = Path(file_path)
    if not path.is_file():
        return {"error": f"File not found: {file_path}"}

    ext = path.suffix.lower()

    if ext == ".pdf":
        result = _extract_pdf(path)
    elif ext == ".docx":
        result = _extract_docx(path)
    elif ext == ".doc":
        result = _extract_doc_binary(path)
    elif ext in (".xlsx", ".xlsm"):
        result = _extract_xlsx(path)
    elif ext == ".xls":
        result = _extract_xls(path)
    elif ext == ".csv":
        result = _extract_csv(path, delimiter=None)
    elif ext == ".tsv":
        result = _extract_csv(path, delimiter="\t")
    elif ext in (
        ".txt",
        ".md",
        ".json",
        ".xml",
        ".html",
        ".htm",
        ".log",
        ".yaml",
        ".yml",
    ):
        result = _extract_plaintext(path)
    else:
        return {
            "error": (
                f"Unsupported format: {ext}. Supported: .pdf, .doc, .docx, .xlsx, .xlsm, "
                f".xls, .csv, .tsv, .txt, .md, .json, .xml, .html, .yaml, .yml, ..."
            )
        }

    result["file"] = str(path)
    result["format"] = ext
    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Error: Usage: python extract_text.py <file_path>")
        sys.exit(1)

    result = extract_text(sys.argv[1])
    if "error" in result:
        print(json.dumps(result, indent=2))
        sys.exit(1)

    print(result["text"])
    print("\n--- Extraction Summary ---")
    print(f"File: {result['file']}")
    print(f"Format: {result['format']}")
    if result.get("pages") is not None:
        print(f"Pages: {result['pages']}")
    print(f"Characters: {result['characters']}")
    if result.get("warnings"):
        for w in result["warnings"]:
            print(f"Warning: {w}")
