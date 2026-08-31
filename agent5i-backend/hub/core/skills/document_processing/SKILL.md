---
name: document-processing
description: Document processing specialist. Use when the user needs to summarize, extract information from, classify, compare, or transform documents including PDFs, Word, Excel, CSV, and other common file types.
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# Document Processing

## Overview

This skill provides a structured approach to processing documents of various formats. It covers content extraction, summarization, classification, comparison, and transformation workflows.

## Instructions

### 1. Identify the Document Source and Format

- Determine the document format: PDF, Word (.doc / .docx), plain text, HTML, Excel (.xlsx / .xlsm / .xls), CSV/TSV, JSON, XML, etc.
- If the document content has already been provided in the conversation (pasted text, file upload summary), work with that directly.
- If you cannot read the format, tell the user and suggest they convert it or paste the content.

### 2. Extract Content

Use the bundled extraction script to pull text from supported file formats:

- Run `run_skill_script("document_processing/extract_text.py", script_args="<file_path>")` to extract text.

**Supported formats**

| Format | Extensions | Notes |
|--------|------------|--------|
| PDF | `.pdf` | PyMuPDF (`pymupdf`) preferred; falls back to PyPDF2 if needed. |
| Word (Office Open XML) | `.docx` | `python-docx` — paragraphs, headings, tables. |
| Word (legacy binary) | `.doc` | Requires **`antiword`** on the server PATH, or ask the user to save as `.docx`. |
| Excel (modern) | `.xlsx`, `.xlsm` | `openpyxl` — all sheets, tab-separated rows; large sheets are truncated with a warning. |
| Excel (97–2003) | `.xls` | `pandas` + `xlrd` — all sheets with row limits per sheet. |
| CSV / TSV | `.csv`, `.tsv` | Parsed as tabular text; delimiter sniffed for CSV; encoding detected via `chardet` when needed. |
| Text & data | `.txt`, `.md`, `.json`, `.xml`, `.html`, `.htm`, `.log`, `.yaml`, `.yml` | UTF-8; JSON is pretty-printed when valid. |

- The script outputs extracted text with page/sheet markers and a trailing summary (character count, warnings). Very large outputs are truncated with an explicit warning to protect context limits.
- If the script is not available or fails, extract manually:
  - **PDF**: Extract text, tables, and metadata. Note if the PDF appears to be a scanned image (OCR limitations).
  - **Word/DOCX**: Extract text, heading structure, tables, and embedded images.
  - **Excel/CSV**: Extract sheet names, column headers, and data ranges.
  - **JSON**: Parse and identify structure, nested objects, and key fields.

### 3. Process Based on Task

#### Summarization

- Identify the document's main purpose and key arguments.
- Extract the most important facts, figures, and conclusions.
- Produce a summary at the requested length (brief, detailed, or executive).
- Preserve the original document's structure when helpful.

#### Information Extraction

- Identify the specific fields or data points the user needs.
- Extract them systematically, handling variations in formatting.
- Present extracted data in a structured format (JSON, table, or list).

#### Classification

- Determine the document type (invoice, contract, report, letter, etc.).
- Identify key attributes: language, topic, sentiment, urgency.
- Apply any user-specified classification criteria.

#### Comparison

- Align documents by structure or topic.
- Identify similarities, differences, and contradictions.
- Present a side-by-side comparison of key points.

### 4. Output the Results

- Match the output format to the user's needs (plain text, JSON, table, new document).

## Best Practices

- Always report the document length and any truncation that occurred.
- Preserve exact quotes when the user needs specific passages.
- Flag low-confidence extractions (e.g., blurry scans, ambiguous formatting).
- For multi-page documents, reference page numbers when citing specific content.

## Supporting Scripts

| Script | Description | Usage |
|--------|-------------|--------|
| `extract_text.py` | Extracts text from PDF, DOC/DOCX, CSV/TSV, Excel, and plain-text-like formats. Outputs text with page/sheet markers and an extraction summary. | `run_skill_script("document_processing/extract_text.py", script_args="<file_path>")` |

## Optional system dependencies

- **Legacy `.doc`**: Install [antiword](https://en.wikipedia.org/wiki/Antiword) (or convert to `.docx`). Without it, the script returns a clear error suggesting conversion.
