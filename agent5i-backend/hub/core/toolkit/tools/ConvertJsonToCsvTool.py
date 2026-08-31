import logging
import ast
import json
import uuid
import csv
from pathlib import Path

from langchain_core.tools import BaseTool
from typing import Union, List

from config.settings import BASE_DIR


USERS_ROOT = Path(BASE_DIR) / "static" / "users"
logger = logging.getLogger(__name__)

class ConvertJsonToCsvTool(BaseTool):
    """A tool for converting JSON data to CSV files"""
    
    name: str = "ConvertJsonToCsvTool"
    description: str = "Convert JSON data to CSV files. Provide result (JSON data)."
    user_id: str | None = None
    
    def _run(self, result: Union[str, List, dict]) -> str:
        """
        Convert a JSON object to a CSV file.
        
        Args:
            result: JSON data to convert (list, dict, or string)
        
        Returns:
            str: JSON string containing success status and file path
        """
        try:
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
                raise ValueError("No data to write to CSV.")
            
            # Generate a unique filename
            file_name = f"ad_metadata_{uuid.uuid4().hex}.csv"
            effective_user_id = self.user_id
            if not effective_user_id:
                logger.warning("ConvertJsonToCsvTool invoked without user_id; falling back to 'shared'")
                effective_user_id = "shared"

            target_dir = USERS_ROOT / str(effective_user_id)
            target_dir.mkdir(parents=True, exist_ok=True)
            csv_file = target_dir / file_name
            
            # Get headers from the first dictionary
            headers = list(result[0].keys())
            
            # Write to CSV
            with open(csv_file, mode='w', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerow(headers)
                
                for record in result:
                    row = []
                    for header in headers:
                        value = record.get(header, '')
                        if isinstance(value, list):
                            value = ', '.join(str(x) for x in value)
                        elif isinstance(value, dict):
                            value = str(value)
                        row.append(value)
                    writer.writerow(row)
            
            print(f"Data successfully written to {csv_file}")
            logger.info("ConvertJsonToCsvTool: wrote %s rows to %s (user_id=%s)", len(result), csv_file, effective_user_id)

            response_path = Path("static") / "users" / str(effective_user_id) / file_name

            result = {
                "success": True,
                "message": str(csv_file),
                "file_path": str(csv_file),
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                    "display_path": str(response_path),
                    "relative_path": str(response_path),
                }
            }

            return result
        
        except Exception as e:
            error_result = {
                "success": False,
                "message": f"Error converting JSON to CSV: {str(e)}",
                "metainfo": {"error": str(e)}
            }
            return error_result
    
    async def _arun(self, result: Union[str, List, dict]) -> str:
        """Async version of the tool"""
        return self._run(result)