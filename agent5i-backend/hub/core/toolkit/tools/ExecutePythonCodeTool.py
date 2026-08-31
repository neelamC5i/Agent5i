import json
import pandas as pd
import numpy as np
from io import StringIO
import traceback
import ast
import os
import re
import math
import datetime
import collections
import copy
import random
import base64
import csv
import hashlib
import itertools
import functools
import statistics
import string
import textwrap
import urllib.parse
import contextlib

import sqlalchemy
import psycopg2
import mysql.connector

from hub.utils.path_utils import resolve_data_path

_CODE_PREVIEW_MAX_LINES = 30
_OUTPUT_LOG_MAX_CHARS = 2000


def _code_preview(python_code: str, max_lines: int = _CODE_PREVIEW_MAX_LINES) -> str:
    """Return a truncated code snippet for log messages."""
    lines = python_code.splitlines()
    if len(lines) <= max_lines:
        return python_code
    preview = "\n".join(lines[:max_lines])
    return f"{preview}\n... ({len(lines) - max_lines} more lines)"


def _log_run_output(stdout_output: str, result_value=None) -> None:
    """Print captured stdout and/or return value to server logs."""
    if stdout_output:
        print(f"ExecutePythonCodeTool stdout:\n{stdout_output}")

    if result_value is not None:
        safe = _make_json_safe(result_value)
        text = json.dumps(safe) if isinstance(safe, (dict, list)) else str(safe)
        if len(text) > _OUTPUT_LOG_MAX_CHARS:
            text = f"{text[:_OUTPUT_LOG_MAX_CHARS]}\n... (truncated, total {len(text)} chars)"
        print(f"ExecutePythonCodeTool return value:\n{text}")


PATH_AWARE_PANDAS_CALLS = {
    "read_csv",
    "read_excel",
    "read_json",
    "read_parquet",
    "read_pickle",
    "read_table",
}


def _resolve_runtime_path(value, *, create: bool = False):
    """Resolve relative file paths against the app's known data roots."""
    if isinstance(value, os.PathLike):
        raw_value = os.fspath(value)
    elif isinstance(value, str):
        raw_value = value
    else:
        return value

    candidate = raw_value.strip()
    if not candidate:
        return value

    if "\n" in candidate or "\r" in candidate:
        return value

    lowered = candidate.lower()
    if lowered.startswith(("http://", "https://", "ftp://", "s3://", "gs://", "data:", "file://")):
        return value

    expanded = os.path.expanduser(candidate)

    try:
        resolved = resolve_data_path(expanded, ensure_exists=not create, create=create)
    except FileNotFoundError:
        return value

    return os.fspath(resolved)


def _safe_open(file, *args, **kwargs):
    mode = kwargs.get("mode")
    if mode is None and args:
        mode = args[0]
    mode = mode or "r"

    should_create = any(flag in mode for flag in ("w", "a", "x", "+"))
    resolved_file = _resolve_runtime_path(file, create=should_create)
    return open(resolved_file, *args, **kwargs)


class _PandasProxy:
    """Expose pandas while resolving relative path arguments for file readers."""

    def __init__(self, module):
        self._module = module

    def __getattr__(self, name):
        attr = getattr(self._module, name)
        if name in PATH_AWARE_PANDAS_CALLS and callable(attr):
            def _wrapped(*args, **kwargs):
                if args:
                    resolved_first_arg = _resolve_runtime_path(args[0])
                    args = (resolved_first_arg, *args[1:])
                elif "filepath_or_buffer" in kwargs:
                    kwargs["filepath_or_buffer"] = _resolve_runtime_path(kwargs["filepath_or_buffer"])
                elif "io" in kwargs:
                    kwargs["io"] = _resolve_runtime_path(kwargs["io"])
                elif "path" in kwargs:
                    kwargs["path"] = _resolve_runtime_path(kwargs["path"])
                return attr(*args, **kwargs)

            return _wrapped
        return attr


SAFE_PANDAS = _PandasProxy(pd)


def _make_json_safe(value):
    if isinstance(value, pd.DataFrame):
        normalized_df = value.astype(object).where(pd.notna(value), None)
        return normalized_df.to_dict(orient="records")

    if isinstance(value, pd.Series):
        normalized_series = value.astype(object).where(pd.notna(value), None)
        return normalized_series.tolist()

    if isinstance(value, np.ndarray):
        return _make_json_safe(value.tolist())

    if isinstance(value, np.generic):
        return _make_json_safe(value.item())

    if isinstance(value, dict):
        return {str(key): _make_json_safe(item) for key, item in value.items()}

    if isinstance(value, (list, tuple, set)):
        return [_make_json_safe(item) for item in value]

    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()

    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None

    return value


def _looks_like_file_path(value: str) -> bool:
    candidate = value.strip()
    if not candidate or "\n" in candidate or "\r" in candidate:
        return False
    if candidate.lower().startswith(("http://", "https://", "ftp://", "s3://", "gs://", "data:")):
        return False
    resolved = _resolve_runtime_path(candidate)
    return isinstance(resolved, str) and os.path.isfile(resolved)


def _build_success_response(output_value, stdout_output: str = ""):
    safe_value = _make_json_safe(output_value)
    message = safe_value
    file_path = None

    if isinstance(safe_value, (dict, list)):
        message = json.dumps(safe_value)
    elif isinstance(safe_value, str):
        message = safe_value
        if _looks_like_file_path(safe_value):
            file_path = os.fspath(_resolve_runtime_path(safe_value.strip()))

    response = {
        "success": True,
        "message": message,
        "metainfo": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0,
            "total_cost": 0,
        },
    }
    if file_path:
        response["file_path"] = file_path
    if stdout_output:
        response["stdout"] = stdout_output
    return response


class ExecutePythonCodeTool:
    """
    Execute Python code. Code must set one of: `result`, `output`, 
    `return_value`, or use `return` via a final expression.
    """
    
    def _run(self, python_code: str, **kwargs) -> dict:
        if not python_code or not python_code.strip():
            print("ExecutePythonCodeTool: no Python code provided")
            return {
                "success": False,
                "message": "No Python code provided",
                "metainfo": {}
            }

        # NOTE: Escape sequence handling is now done in services.py BEFORE data substitution.
        # This ensures code-level escapes are converted to actual characters, while
        # data-level escapes (from json.dumps() output) remain intact.
        # 
        # We do NOT do any unescaping here to avoid breaking embedded data.

        # Globals available to user code
        safe_import = __import__

        def _safe_import(name, globals=None, locals=None, fromlist=(), level=0):
            module = safe_import(name, globals, locals, fromlist, level)
            if name == "pandas" or name.startswith("pandas."):
                return SAFE_PANDAS
            return module

        exec_globals = {
            "__builtins__": {
                "__import__": _safe_import,
                "abs": abs,
                "min": min,
                "max": max,
                "sum": sum,
                "len": len,
                "range": range,
                "print": print,
                "list": list,
                "dict": dict,
                "set": set,
                "tuple": tuple,
                "str": str,
                "int": int,
                "float": float,
                "bool": bool,
                "enumerate": enumerate,
                "zip": zip,
                "isinstance": isinstance,
                "type": type,
                "hasattr": hasattr,
                "getattr": getattr,
                "Exception": Exception,
                "ValueError": ValueError,
                "TypeError": TypeError,
                "KeyError": KeyError,
                "AttributeError": AttributeError,
                "IndexError": IndexError,
                "chr": chr,
                "ord": ord,
                'all': all,
                'sorted': sorted,
                'any': any,
                'round': round,
                "open": _safe_open,
                "map": map,
                "filter": filter,
                "reversed": reversed,
                "iter": iter,
                "next": next,
                "repr": repr,
                "format": format,
                "bytes": bytes,
                "bytearray": bytearray,
                "super": super,
                "property": property,
                "staticmethod": staticmethod,
                "classmethod": classmethod,
                "callable": callable,
                "setattr": setattr,
                "delattr": delattr,
                "vars": vars,
                "dir": dir,
                "id": id,
                "pow": pow,
                "divmod": divmod,
                "hex": hex,
                "oct": oct,
                "bin": bin,
                "frozenset": frozenset,
                "slice": slice,
                "RuntimeError": RuntimeError,
                "FileNotFoundError": FileNotFoundError,
                "IOError": IOError,
                "ZeroDivisionError": ZeroDivisionError,
                "OverflowError": OverflowError,
                "NotImplementedError": NotImplementedError,
                "StopIteration": StopIteration,
            },
            "json": json,
            "pd": SAFE_PANDAS,
            "np": np,
            "StringIO": StringIO,
            "ast": ast,
            "os": os,
            "re": re,
            "math": math,
            "datetime": datetime,
            "timedelta": datetime.timedelta,
            "collections": collections,
            "Counter": collections.Counter,
            "defaultdict": collections.defaultdict,
            "OrderedDict": collections.OrderedDict,
            "copy": copy,
            "deepcopy": copy.deepcopy,
            "random": random,
            "base64": base64,
            "csv": csv,
            "hashlib": hashlib,
            "itertools": itertools,
            "functools": functools,
            "statistics": statistics,
            "string": string,
            "textwrap": textwrap,
            "urllib": urllib,
            "urlparse": urllib.parse,
            "sqlalchemy": sqlalchemy,
            "psycopg2": psycopg2,
            "mysql": mysql
        }

        # Local namespace for execution
        exec_locals = {}
        stdout_capture = StringIO()
        
        try:
            # Wrap code in a function to handle return statements properly
            indented_lines = []
            for line in python_code.split('\n'):
                if line.strip():  # Non-empty line
                    indented_lines.append('    ' + line)
                else:  # Empty line - preserve it
                    indented_lines.append('')
            indented_code = '\n'.join(indented_lines)
            wrapped_code = f"""def _execute_code():
{indented_code}

# Execute the function and capture return value
try:
    return_value = _execute_code()
    if return_value is not None:
        result = return_value
except TypeError:
    # Function doesn't return anything or returns None
    pass
"""
            with contextlib.redirect_stdout(stdout_capture):
                exec(wrapped_code, exec_globals, exec_locals)

            stdout_output = stdout_capture.getvalue().strip()

            # Priority order for outputs
            for key in ("return_value", "result", "output"):
                if key in exec_locals and exec_locals[key] is not None:
                    _log_run_output(stdout_output, exec_locals[key])
                    return _build_success_response(exec_locals[key], stdout_output)

            if stdout_output:
                _log_run_output(stdout_output)
                return _build_success_response(stdout_output)

            print(
                "ExecutePythonCodeTool: code executed but produced no output "
                f"(lines={len(python_code.splitlines())}, chars={len(python_code)})\n"
                f"{_code_preview(python_code)}"
            )
            return {
                "success": False,
                "message": (
                    "Code executed but produced no output. "
                    "Use `return`, or set `result` / `output` with the data "
                    "the next step needs (JSON, CSV text, or a file path)."
                ),
                "metainfo": {}
            }

        except Exception as e:
            tb = traceback.format_exc()
            print(
                f"ExecutePythonCodeTool failed: {type(e).__name__}: {e} "
                f"(lines={len(python_code.splitlines())}, chars={len(python_code)})\n"
                f"Code preview:\n{_code_preview(python_code)}\n"
                f"Traceback:\n{tb}"
            )
            return {
                "success": False,
                "message": f"Error executing code: {e}",
                "traceback": tb,
                "metainfo": {}
            }
