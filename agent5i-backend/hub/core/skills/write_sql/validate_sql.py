#!/usr/bin/env python3
"""
SQL syntax validation script for the write_sql skill.

Parses SQL using sqlparse and reports whether it is syntactically valid.
Accepts SQL text via a file path argument or from stdin.

Usage:
    python validate_sql.py <file_path>
    echo "SELECT * FROM users" | python validate_sql.py

Output (JSON):
    {
        "valid": true,
        "statements": [
            {"type": "SELECT", "tables": ["users"]}
        ]
    }
"""

import json
import re
import sys
from pathlib import Path

try:
    import sqlparse
except ImportError:
    print(json.dumps({"error": "sqlparse is not installed. Install with: pip install sqlparse"}))
    sys.exit(1)


def _extract_tables(statement):
    """Best-effort table name extraction from a parsed statement."""
    tables = set()
    tokens = str(statement)
    for match in re.finditer(
        r'\bFROM\s+([^\s,;()+]+)'
        r'|\bJOIN\s+([^\s,;()+]+)'
        r'|\bINTO\s+([^\s,;()+]+)'
        r'|\bUPDATE\s+([^\s,;()+]+)',
        tokens, re.IGNORECASE,
    ):
        for group in match.groups():
            if group:
                tables.add(group.strip('`"[]'))
    return sorted(tables)


def validate_sql(sql_text: str) -> dict:
    sql_text = sql_text.strip()
    if not sql_text:
        return {"valid": False, "error": "Empty SQL input."}

    try:
        parsed = sqlparse.parse(sql_text)
    except Exception as e:
        return {"valid": False, "error": f"Parse error: {e}"}

    if not parsed or all(str(s).strip() == "" for s in parsed):
        return {"valid": False, "error": "No valid SQL statements found."}

    statements = []
    for stmt in parsed:
        stmt_str = str(stmt).strip()
        if not stmt_str:
            continue
        stmt_type = stmt.get_type() or "UNKNOWN"
        tables = _extract_tables(stmt)
        statements.append({"type": stmt_type, "tables": tables})

    return {"valid": True, "statements": statements}


if __name__ == "__main__":
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        if path.is_file():
            sql_text = path.read_text(encoding="utf-8")
        else:
            sql_text = " ".join(sys.argv[1:])
    elif not sys.stdin.isatty():
        sql_text = sys.stdin.read()
    else:
        print(json.dumps({"error": "Usage: python validate_sql.py <file_or_sql_text> OR pipe SQL via stdin"}))
        sys.exit(1)

    result = validate_sql(sql_text)
    print(json.dumps(result, indent=2))
