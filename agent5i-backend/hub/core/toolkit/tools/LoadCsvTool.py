import logging

import pandas as pd
from langchain_core.tools import BaseTool

from hub.utils.path_utils import resolve_data_path


logger = logging.getLogger(__name__)

class LoadCsvTool(BaseTool):
    """A tool for loading CSV files into pandas DataFrames"""
    
    name: str = "LoadCsvTool"
    description: str = "Load a CSV file and return its contents as a list of dictionaries (one dict per row)."
    
    def _read_csv_robust(self, file_path: str, max_skip_rows: int = 10) -> "pd.DataFrame":
        """
        Load CSV, retrying with skiprows when the file has leading title/comment lines
        that cause a field-count mismatch (e.g. line 1 has 1 field, line 3 has 6).
        Only accepts a retry parse if the result has at least 2 columns (avoids
        accepting a single-column parse where the rest of the file was squashed).
        """
        try:
            logger.info("LoadCsvTool reading CSV file: path=%s", file_path)
            df = pd.read_csv(file_path)
            # If initial read returned only 1 column but file has comma-separated lines,
            # retry with skiprows to use a proper header row (some pandas versions
            # don't raise and instead produce a single column with truncated values).
            if len(df.columns) == 1 and max_skip_rows > 0:
                logger.info(
                    "LoadCsvTool detected single-column CSV, trying skiprows fallback: path=%s max_skip_rows=%s",
                    file_path,
                    max_skip_rows,
                )
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    first_lines = [f.readline() for _ in range(max_skip_rows + 5)]
                if any("," in line for line in first_lines[1:]):
                    for skip in range(1, max_skip_rows + 1):
                        try:
                            df_retry = pd.read_csv(file_path, skiprows=skip)
                            if len(df_retry.columns) >= 2:
                                logger.info(
                                    "LoadCsvTool recovered CSV with skiprows fallback: path=%s skiprows=%s columns=%s",
                                    file_path,
                                    skip,
                                    len(df_retry.columns),
                                )
                                return df_retry
                        except (pd.errors.ParserError, pd.errors.EmptyDataError):
                            logger.debug(
                                "LoadCsvTool skiprows retry failed: path=%s skiprows=%s",
                                file_path,
                                skip,
                            )
                            continue
            return df
        except pd.errors.ParserError as e:
            logger.warning("LoadCsvTool parser error, attempting skiprows recovery: path=%s error=%s", file_path, e)
            err_msg = str(e).lower()
            if "expected" not in err_msg or "fields" not in err_msg:
                raise
            for skip in range(1, max_skip_rows + 1):
                try:
                    df = pd.read_csv(file_path, skiprows=skip)
                    if len(df.columns) >= 2:
                        logger.info(
                            "LoadCsvTool recovered from parser error with skiprows: path=%s skiprows=%s columns=%s",
                            file_path,
                            skip,
                            len(df.columns),
                        )
                        return df
                except (pd.errors.ParserError, pd.errors.EmptyDataError):
                    logger.debug(
                        "LoadCsvTool parser recovery retry failed: path=%s skiprows=%s",
                        file_path,
                        skip,
                    )
                    continue
            raise

    def _run(self, file_path: str, **kwargs) -> dict:
        """
        Load a CSV file and return its contents.
        
        Args:
            file_path: Path to the CSV file to load
            mode: Processing mode (optional)
            
        Returns:
            dict: Result containing the CSV data or error message
        """
        try:
            logger.info("LoadCsvTool started: file_path=%s", file_path)
            # Validate file path
            if not file_path or file_path.strip() == '':
                raise ValueError("File path cannot be empty")

            csv_path = resolve_data_path(file_path, ensure_exists=True)
            resolved_file_path = str(csv_path)
            logger.info("LoadCsvTool resolved file path: input=%s resolved=%s", file_path, resolved_file_path)

            if csv_path.is_dir():
                raise ValueError(f"Expected a CSV file path but got a directory: {csv_path}")
            
            # Check if it's a CSV file
            if not resolved_file_path.lower().endswith('.csv'):
                raise ValueError("File must be a CSV file (.csv extension)")
            
            # Load the CSV file; retry with skiprows if file has leading title/comment lines
            df = self._read_csv_robust(resolved_file_path)
            
            # Convert DataFrame to list of dictionaries (one dict per row)
            # Convert all values to strings to ensure consistent type handling
            list_of_dicts = []
            for index, row in df.iterrows():
                row_dict = {}
                for col in df.columns:
                    row_dict[col] = str(row[col])
                list_of_dicts.append(row_dict)
            
            rows_count = len(df)
            columns_count = len(df.columns)
            del df
            
            result = {
                "success": True,
                "message": str(list_of_dicts),
                "metainfo": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "total_cost": 0,
                    "rows": rows_count,
                    "columns": columns_count,
                    "file_path": resolved_file_path
                }
            }

            logger.info(
                "LoadCsvTool completed: path=%s rows=%s columns=%s",
                resolved_file_path,
                rows_count,
                columns_count,
            )
            
            return result
        
        except FileNotFoundError as e:
            logger.warning("LoadCsvTool file not found: file_path=%s error=%s", file_path, e)
            error_result = {
                "success": False,
                "message": f"File not found: {str(e)}",
                "metainfo": {"error": str(e), "file_path": file_path}
            }
            return error_result
            
        except pd.errors.EmptyDataError:
            logger.warning("LoadCsvTool empty CSV file: file_path=%s", file_path)
            error_result = {
                "success": False,
                "message": "The CSV file is empty",
                "metainfo": {"error": "EmptyDataError", "file_path": file_path}
            }
            return error_result
            
        except pd.errors.ParserError as e:
            logger.warning("LoadCsvTool parser error: file_path=%s error=%s", file_path, e)
            error_result = {
                "success": False,
                "message": f"Error parsing CSV file: {str(e)}",
                "metainfo": {"error": str(e), "file_path": file_path}
            }
            return error_result
            
        except Exception as e:
            logger.exception("LoadCsvTool failed: file_path=%s", file_path)
            error_result = {
                "success": False,
                "message": f"Error loading CSV file: {str(e)}",
                "metainfo": {"error": str(e), "file_path": file_path}
            }
            return error_result
    
    async def _arun(self, file_path: str, **kwargs) -> dict:
        """Async version of the tool"""
        return self._run(file_path, **kwargs)