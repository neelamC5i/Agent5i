#!/usr/bin/env python3
"""
Data profiling script for the data_analysis skill.

Reads a CSV or JSON file and outputs per-column statistics as JSON to stdout.

Usage:
    python profile_data.py <file_path>

Output (JSON):
    {
        "file": "...",
        "rows": N,
        "columns": N,
        "profile": {
            "column_name": {
                "dtype": "...",
                "count": N,
                "nulls": N,
                "unique": N,
                "min": ...,
                "max": ...,
                "mean": ...,
                "median": ...,
                "stddev": ...,
                "top_values": [["value", count], ...]
            }
        }
    }
"""

import json
import sys
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    print(json.dumps({"error": "pandas is not installed"}))
    sys.exit(1)


def profile_file(file_path: str) -> dict:
    path = Path(file_path)
    if not path.is_file():
        return {"error": f"File not found: {file_path}"}

    ext = path.suffix.lower()
    try:
        if ext == ".csv":
            df = pd.read_csv(path)
        elif ext == ".json":
            df = pd.read_json(path)
        elif ext in (".xls", ".xlsx"):
            df = pd.read_excel(path)
        else:
            return {"error": f"Unsupported format: {ext}. Supported: .csv, .json, .xls, .xlsx"}
    except Exception as e:
        return {"error": f"Failed to read {file_path}: {e}"}

    profile = {}
    for col in df.columns:
        series = df[col]
        stats = {
            "dtype": str(series.dtype),
            "count": int(series.count()),
            "nulls": int(series.isna().sum()),
            "unique": int(series.nunique()),
        }

        if pd.api.types.is_numeric_dtype(series):
            stats["min"] = _safe_scalar(series.min())
            stats["max"] = _safe_scalar(series.max())
            stats["mean"] = _safe_scalar(series.mean())
            stats["median"] = _safe_scalar(series.median())
            stats["stddev"] = _safe_scalar(series.std())
        else:
            top = series.value_counts().head(5)
            stats["top_values"] = [[str(k), int(v)] for k, v in top.items()]

        profile[col] = stats

    return {
        "file": str(path),
        "rows": len(df),
        "columns": len(df.columns),
        "profile": profile,
    }


def _safe_scalar(val):
    """Convert numpy/pandas scalars to native Python types for JSON."""
    if pd.isna(val):
        return None
    try:
        if hasattr(val, "item"):
            return val.item()
        return val
    except (ValueError, TypeError):
        return str(val)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: python profile_data.py <file_path>"}))
        sys.exit(1)

    result = profile_file(sys.argv[1])
    print(json.dumps(result, indent=2, default=str))
