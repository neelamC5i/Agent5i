# file_ops_server.py
from typing import Dict, Any, List, Optional
import os
import sys
import json
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
import pandas as pd
import chardet
from datetime import datetime

# Try to import PDF libraries
try:
    from PyPDF2 import PdfReader
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

load_dotenv()

mcp = FastMCP("File Operations")

# Root directory for all file operations — the Django static folder
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
STATIC_ROOT = BASE_DIR / "static"

# Ensure the static directory exists
STATIC_ROOT.mkdir(parents=True, exist_ok=True)

# Ensure users directory exists
USERS_ROOT = STATIC_ROOT / "users"
USERS_ROOT.mkdir(parents=True, exist_ok=True)

def resolve_path(file_path: str, user_id: str) -> Path:
    """
    Resolve file path under static/users/{user_id}/
    Prevents cross-user access.
    Accepts either a user-relative path like ``foo.xlsx`` or an already-expanded
    path like ``static/users/{user_id}/foo.xlsx`` and normalizes both to the same
    location under the authenticated user's directory.
    Path traversal outside the user directory is prevented.
    LLM-generated prefixes like 'sandbox:' and 'file://' are stripped.
    """

    if not user_id:
        raise ValueError("User context missing for file operation")

    # User root
    user_root = USERS_ROOT / str(user_id)
    user_root.mkdir(parents=True, exist_ok=True)

    # Strip prefixes
    for prefix in ("sandbox:", "file://"):
        if file_path.startswith(prefix):
            file_path = file_path[len(prefix):]

    file_path = file_path.strip()

    user_prefix = f"static/users/{user_id}/"
    users_prefix = f"users/{user_id}/"
    static_prefix = "static/"
    if file_path.startswith(user_prefix):
        file_path = file_path[len(user_prefix):]
    elif file_path.startswith(users_prefix):
        file_path = file_path[len(users_prefix):]
    elif file_path.startswith(static_prefix):
        file_path = file_path[len(static_prefix):]

    path = Path(file_path)

    # Always resolve under user directory
    resolved = (user_root / path).resolve()

    # Prevent traversal
    if not str(resolved).startswith(str(user_root.resolve())):
        raise ValueError(
            f"Access denied: path resolves outside user directory."
            f"All file operations are restricted to: {USERS_ROOT}"
        )
    
    return resolved

def _detect_header_row(file_path: Path, delimiter: str, encoding: str, max_scan: int = 20) -> int:
    """Auto-detect the header row by finding the first row whose column count
    matches the majority of data rows. Skips title/description rows that have
    fewer fields than the actual data."""
    import csv
    
    with open(file_path, 'r', encoding=encoding, newline='') as f:
        reader = csv.reader(f, delimiter=delimiter)
        rows = []
        for i, row in enumerate(reader):
            if i >= max_scan:
                break
            rows.append((i, len(row)))
    
    if not rows:
        return 0
    
    # Find the most common column count (excluding count of 1, which is likely a title row)
    from collections import Counter
    col_counts = Counter(count for _, count in rows if count > 1)
    if not col_counts:
        return 0
    
    most_common_count = col_counts.most_common(1)[0][0]
    
    # Return the index of the first row that matches the most common column count
    for idx, count in rows:
        if count == most_common_count:
            return idx
    
    return 0

@mcp.tool()
async def read_csv(
    file_path: str,
    user_id: str,
    delimiter: Optional[str] = None,
    encoding: Optional[str] = None,
    skiprows: Optional[int] = None
) -> Dict[str, Any]:
    """
    Read a CSV file and return its contents as a list of dictionaries.
    All file paths are resolved relative to the static directory.
    Automatically detects and skips title/description rows above the actual header.
    
    Args:
        file_path (str): Path to the CSV file (relative to the static folder)
        user_id (str): The user ID for file access isolation
        delimiter (str, optional): CSV delimiter (default: ',')
        encoding (str, optional): File encoding (auto-detected if not provided)
        skiprows (int, optional): Number of rows to skip from the top before reading
            the header. If not provided, auto-detection is attempted on parse errors.
    
    Returns:
        dict: CSV data as list of dictionaries
    """
    try:
        path = resolve_path(file_path, user_id)
        
        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}"
            }
        
        # Auto-detect encoding if not provided
        if encoding is None:
            with open(path, 'rb') as f:
                result = chardet.detect(f.read(100000))
                encoding = result.get('encoding', 'utf-8')
        
        sep = delimiter if delimiter else ','
        
        # First attempt: use skiprows if provided, otherwise read normally
        try:
            if skiprows is not None:
                df = pd.read_csv(path, delimiter=sep, encoding=encoding, skiprows=skiprows)
            else:
                df = pd.read_csv(path, delimiter=sep, encoding=encoding)
        except pd.errors.ParserError:
            # Auto-detect the real header row and retry
            header_row = _detect_header_row(path, sep, encoding)
            if header_row > 0:
                df = pd.read_csv(
                    path, delimiter=sep, encoding=encoding, header=[0],
                    skiprows=range(0, header_row)
                )
            else:
                raise
        
        # Convert to list of dictionaries
        data = df.to_dict('records')
        
        return {
            "success": True,
            "data": data,
            "row_count": len(data),
            "columns": list(df.columns),
            "encoding": encoding
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def write_csv(
    file_path: str,
    user_id: str,
    data: List[Dict[str, Any]],
    delimiter: Optional[str] = None
) -> Dict[str, Any]:
    """
    Write data to a CSV file.
    All file paths are resolved relative to the static directory.
    
    Args:
        file_path (str): Path to the CSV file to write (relative to the static folder)
        user_id (str): The user ID for file access isolation
        data (List[Dict]): List of dictionaries to write
        delimiter (str, optional): CSV delimiter (default: ',')
    
    Returns:
        dict: Result of the write operation
    """
    try:
        path = resolve_path(file_path, user_id)
        
        # Create directory if it doesn't exist
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Convert to DataFrame
        df = pd.DataFrame(data)
        
        # Write CSV
        df.to_csv(path, index=False, sep=delimiter if delimiter else ',')
        
        return {
            "success": True,
            "message": f"Successfully wrote {len(data)} rows to {file_path}",
            "file_path": str(path),
            "row_count": len(data)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def read_excel(
    file_path: str,
    user_id: str,
    sheet_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Read an Excel file and return its contents.
    All file paths are resolved relative to the static directory.
    
    Args:
        file_path (str): Path to the Excel file (relative to the static folder)
        user_id (str): The user ID for file access isolation
        sheet_name (str, optional): Name of the sheet to read. If not provided,
            reads the first sheet. Pass "all" to read all sheets.
    
    Returns:
        dict: Excel data as list of dictionaries
    """
    try:
        path = resolve_path(file_path, user_id)
        
        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}"
            }
        
        if sheet_name and sheet_name.lower() == "all":
            # Read all sheets — returns dict of {sheet_name: DataFrame}
            sheets_dict = pd.read_excel(path, sheet_name=None)
            all_sheets = {}
            total_rows = 0
            for name, df in sheets_dict.items():
                records = df.to_dict('records')
                all_sheets[str(name)] = {
                    "data": records,
                    "row_count": len(records),
                    "columns": list(df.columns),
                }
                total_rows += len(records)
            return {
                "success": True,
                "sheets": all_sheets,
                "sheet_count": len(all_sheets),
                "total_row_count": total_rows,
            }
        else:
            # Read a single sheet (first sheet by default)
            df = pd.read_excel(path, sheet_name=sheet_name if sheet_name else 0)
            data = df.to_dict('records')
            
            return {
                "success": True,
                "data": data,
                "row_count": len(data),
                "columns": list(df.columns),
                "sheet_name": sheet_name if sheet_name else "Sheet1"
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def write_excel(
    file_path: str,
    user_id: str,
    data: List[Dict[str, Any]],
    sheet_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Write data to an Excel file.
    All file paths are resolved relative to the static directory.
    
    Args:
        file_path (str): Path to the Excel file to write (relative to the static folder)
        user_id (str): The user ID for file access isolation
        data (List[Dict]): List of dictionaries to write
        sheet_name (str, optional): Name of the sheet (default: 'Sheet1')
    
    Returns:
        dict: Result of the write operation
    """
    try:
        path = resolve_path(file_path, user_id)
        
        # Create directory if it doesn't exist
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Convert to DataFrame
        df = pd.DataFrame(data)
        
        # Write Excel
        sheet_name = sheet_name if sheet_name else 'Sheet1'
        df.to_excel(path, sheet_name=sheet_name, index=False)
        
        return {
            "success": True,
            "message": f"Successfully wrote {len(data)} rows to {file_path}",
            "file_path": str(path),
            "row_count": len(data),
            "sheet_name": sheet_name
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def read_json(file_path: str, user_id: str) -> Dict[str, Any]:
    """
    Read a JSON file and return its contents.
    All file paths are resolved relative to the static directory.
    
    Args:
        file_path (str): Path to the JSON file (relative to the static folder)
        user_id (str): The user ID for file access isolation
    
    Returns:
        dict: JSON data
    """
    try:
        path = resolve_path(file_path, user_id)
        
        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}"
            }
        
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return {
            "success": True,
            "data": data
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def write_json(
    file_path: str,
    user_id: str,
    data: Any,
    indent: Optional[int] = None
) -> Dict[str, Any]:
    """
    Write data to a JSON file.
    All file paths are resolved relative to the static directory.
    
    Args:
        file_path (str): Path to the JSON file to write (relative to the static folder)
        user_id (str): The user ID for file access isolation
        data (Any): Data to write (will be JSON serialized)
        indent (int, optional): JSON indentation (default: None)
    
    Returns:
        dict: Result of the write operation
    """
    try:
        path = resolve_path(file_path, user_id)
        
        # Create directory if it doesn't exist
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
        
        return {
            "success": True,
            "message": f"Successfully wrote JSON to {file_path}",
            "file_path": str(path)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

@mcp.tool()
async def read_pdf_text(file_path: str, user_id: str) -> Dict[str, Any]:
    """
    Extract text from a PDF file.
    All file paths are resolved relative to the static directory.
    
    Args:
        file_path (str): Path to the PDF file (relative to the static folder)
        user_id (str): The user ID for file access isolation
    
    Returns:
        dict: Extracted text from PDF
    """
    try:
        if not PDF_AVAILABLE:
            return {
                "success": False,
                "error": "PyPDF2 is not installed. Please install it to use PDF functionality."
            }
        
        path = resolve_path(file_path, user_id)
        
        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}"
            }
        
        reader = PdfReader(path)
        text_parts = []
        
        for page in reader.pages:
            text_parts.append(page.extract_text())
        
        full_text = "\n\n".join(text_parts)
        
        return {
            "success": True,
            "text": full_text,
            "page_count": len(reader.pages),
            "character_count": len(full_text)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def read_pdf_with_links(file_path: str, user_id: str) -> Dict[str, Any]:
    """
    Extract text AND hyperlink URLs from a PDF file.
    All file paths are resolved relative to the static directory.

    Args:
        file_path (str): Path to the PDF file (relative to the static folder)
        user_id (str): The user ID for file access isolation

    Returns:
        dict: Extracted text plus the list of link URLs found in the PDF
    """
    try:
        if not PDF_AVAILABLE:
            return {
                "success": False,
                "error": "PyPDF2 is not installed. Please install it to use PDF functionality."
            }

        path = resolve_path(file_path, user_id)

        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}"
            }

        reader = PdfReader(path)
        text_parts = []
        links = []

        for page_index, page in enumerate(reader.pages):
            page_number = page_index + 1

            # Extract visible text (same behavior as read_pdf_text)
            text_parts.append(page.extract_text())

            # Extract hyperlink URLs from the page's link annotations
            try:
                annots = page.get("/Annots")
                if annots:
                    for annot in annots:
                        try:
                            obj = annot.get_object()
                            if obj.get("/Subtype") == "/Link":
                                action = obj.get("/A")
                                if action:
                                    uri = action.get_object().get("/URI")
                                    if uri:
                                        links.append({
                                            "page": page_number,
                                            "url": str(uri)
                                        })
                        except Exception:
                            # Skip malformed annotations without aborting extraction
                            continue
            except Exception:
                # Skip pages whose annotations cannot be read
                continue

        full_text = "\n\n".join(text_parts)

        return {
            "success": True,
            "text": full_text,
            "links": links,
            "link_count": len(links),
            "page_count": len(reader.pages),
            "character_count": len(full_text)
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def get_file_info(file_path: str, user_id: str) -> Dict[str, Any]:
    """
    Get file metadata (size, modified date, etc.).
    All file paths are resolved relative to the static directory.
    
    Args:
        file_path (str): Path to the file (relative to the static folder)
        user_id (str): The user ID for file access isolation
    
    Returns:
        dict: File information
    """
    try:
        path = resolve_path(file_path, user_id)
        
        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}"
            }
        
        stat = path.stat()
        
        return {
            "success": True,
            "file_path": str(path),
            "name": path.name,
            "size": stat.st_size,
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "extension": path.suffix,
            "is_file": path.is_file(),
            "is_dir": path.is_dir()
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

if __name__ == "__main__":
    mcp.run(transport="stdio")
