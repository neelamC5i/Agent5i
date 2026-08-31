import logging
import pandas as pd
import ast
from pathlib import Path
from hub.utils.path_utils import resolve_data_path


logger = logging.getLogger(__name__)

def LoadExcelTool(metadata={}):
    """
    This method is used to load an Excel file.
    Args:
        metadata: dict containing:
            file_path: path to the Excel file
            sheet_name: name or index of the sheet to read (optional, defaults to 0)
            column: string or list of column names to extract
            duplicates: column name to check for duplicates
            status: status column name for filtering
            rows: number of rows to cap the result
    """
    file_path = metadata.get('file_path', '')
    sheet_name = metadata.get('sheet_name', 0)  # Default to first sheet if not specified
    column = metadata.get('column', '')
    duplicates = metadata.get('duplicates', '')
    status = metadata.get('status', '')
    row_cap = metadata.get('rows', '')
    
    if row_cap and row_cap != 'N/A':
        row_cap = int(row_cap)
    else:
        row_cap = None

    try:
        logger.info(
            "LoadExcelTool started: file_path=%s sheet_name=%s column=%s duplicates=%s status=%s rows=%s",
            file_path,
            sheet_name,
            column,
            duplicates,
            status,
            row_cap,
        )
        if not file_path or str(file_path).strip() == '':
            raise ValueError("File path cannot be empty")

        excel_path = resolve_data_path(file_path, ensure_exists=True)
        logger.info("LoadExcelTool resolved file path: input=%s resolved=%s", file_path, excel_path)
        if excel_path.is_dir():
            raise ValueError(f"Expected an Excel file path but got a directory: {excel_path}")

        suffix = excel_path.suffix.lower()
        if suffix not in {'.xls', '.xlsx', '.xlsm', '.xlsb'}:
            raise ValueError(f"File must be an Excel file, got: {excel_path.name}")

        df = pd.read_excel(excel_path, sheet_name=sheet_name)
        logger.info(
            "LoadExcelTool loaded worksheet: path=%s sheet_name=%s rows=%s columns=%s",
            excel_path,
            sheet_name,
            len(df),
            len(df.columns),
        )
     
        if duplicates and duplicates != 'N/A':
            before_count = len(df)
            df = df.drop_duplicates(subset=[duplicates])
            logger.info(
                "LoadExcelTool removed duplicates: path=%s column=%s before=%s after=%s",
                excel_path,
                duplicates,
                before_count,
                len(df),
            )
            # Save back to the same sheet in Excel file
            with pd.ExcelWriter(excel_path, mode='a', if_sheet_exists='replace') as writer:
                df.to_excel(writer, sheet_name=sheet_name, index=False)

            if column and column != 'N/A':
                # Handles Column Input : Str, list and Dict 
                if isinstance(column, str):
                    try:
                        column_eval = ast.literal_eval(column)
                        
                        if isinstance(column_eval, list):
                            column_eval = [col.strip() for col in column_eval]
                        else:
                            column_eval = [column.strip()]
                    
                    except (ValueError, SyntaxError):
                        if "," in column:
                            column_eval = [col.strip() for col in column.split(",")]
                        else:
                            column_eval = [column.strip()]
                else:
                    column_eval = column

                if isinstance(column_eval, str):
                    df = df[[column_eval]]
                elif isinstance(column_eval, list):
                    df = df[column_eval]
                logger.info(
                    "LoadExcelTool filtered columns: path=%s selected_columns=%s",
                    excel_path,
                    column_eval,
                )

        if status:
             df = df[df[status] != 'true'].head(row_cap) if row_cap is not None else df[df[status] != 'true']
             df[column] = "true"
             logger.info(
                 "LoadExcelTool applied status filter: path=%s status_column=%s rows=%s",
                 excel_path,
                 status,
                 len(df),
             )

        string_list = []
        
        for index, row in df.iterrows():
            if row_cap is not None and index >= row_cap:
                break
            row_dct = {}
            for col in df.columns:
                row_dct[col] = str(row[col])
            string_list.append(row_dct)

        del df

        meta_info = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
            "file_path": str(excel_path),
        }

        return {
            "success": True,
            "message": str(string_list),
            "metainfo": meta_info
        }
    except Exception as e:
        logger.exception(
            "LoadExcelTool failed: file_path=%s sheet_name=%s column=%s duplicates=%s status=%s rows=%s",
            file_path,
            sheet_name,
            column,
            duplicates,
            status,
            row_cap,
        )
        return {
            "success": False,
            "message": f"Error loading Excel file: {str(e)}",
            "metainfo": {
                "error": str(e),
                "file_path": file_path,
            }
        }
