import ast
import json
import logging
import uuid
import xlsxwriter
from pathlib import Path

from config.settings import BASE_DIR


USERS_ROOT = Path(BASE_DIR) / "static" / "users"
logger = logging.getLogger(__name__)

def ConvertJsonToExcelTool(metadata={}):
    """
    Convert a JSON object to an Excel file.
    """
    
    # Get the result data
    result = metadata.get("result", [])

    filename = metadata.get("filename", 'ad_metadata_')
    user_id = metadata.get("user_id")
    
    # Parse string if needed
    if isinstance(result, str):
        try:
            result = ast.literal_eval(result)
        except (ValueError, SyntaxError):
            result = json.loads(result)
    
    # Ensure result is a list of dictionaries
    if isinstance(result, dict):
        result = [result]
    elif not isinstance(result, list):
        raise ValueError("The result should be a list of dictionaries.")
    
    if not result:
        raise ValueError("No data to write to Excel.")
    
    # Generate a unique filename to prevent race conditions
    file_name = f"{filename}{uuid.uuid4().hex}.xlsx"
    if not user_id:
        logger.warning("ConvertJsonToExcelTool invoked without user_id; falling back to 'shared'")
        user_id = "shared"

    target_dir = USERS_ROOT / str(user_id)

    target_dir.mkdir(parents=True, exist_ok=True)
    excel_file = target_dir / file_name
    
    # Get headers from the first dictionary
    headers = list(result[0].keys())
    
    # Create a new Excel workbook and add a worksheet
    workbook = xlsxwriter.Workbook(str(excel_file))
    worksheet = workbook.add_worksheet()
    
    # Write headers
    for col, header in enumerate(headers):
        worksheet.write(0, col, header)
    
    # Write data rows
    for row, record in enumerate(result, start=1):
        for col, header in enumerate(headers):
            value = record.get(header, '')
            # Convert lists and sets to comma-separated strings if necessary
            if isinstance(value, (list, set)):
                value = ', '.join(str(x) for x in value)
            # Convert dictionaries to their string representation
            elif isinstance(value, dict):
                value = str(value)
            worksheet.write(row, col, value)
    
    # Close the workbook
    workbook.close()
    
    print(f"Data successfully written to {excel_file}")
    logger.info("ConvertJsonToExcelTool: wrote %s rows to %s (user_id=%s)", len(result), excel_file, user_id)

    response_path = Path("static") / "users" / str(user_id) / file_name

    meta_info = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0,
        "display_path": str(response_path),
        "relative_path": str(response_path),
    }

    return {
        "success": True,
        "message": str(excel_file),
        "file_path": str(excel_file),
        "metainfo": meta_info
    }
