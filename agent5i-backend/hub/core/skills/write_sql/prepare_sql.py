#!/usr/bin/env python3
"""
One-shot format + validate for the write_sql skill.

Use this instead of calling format_sql.py and validate_sql.py separately to avoid
redundant tool calls and duplicate validation.

Usage:
    echo "SELECT 1" | python prepare_sql.py
    python prepare_sql.py path/to/query.sql
    python prepare_sql.py --no-format   # validate only (stdin or file)

Output (JSON on stdout):
    {
      "formatted_sql": "<pretty-printed SQL unless --no-format>",
      "valid": true,
      "statements": [ ... ]
    }
    On parse failure, includes "error" instead of/in addition to statements.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from format_sql import format_sql
from validate_sql import validate_sql


def _read_sql() -> str:
    args = [a for a in sys.argv[1:] if a != "--no-format"]
    if args:
        path = Path(args[0])
        if path.is_file():
            return path.read_text(encoding="utf-8")
        return " ".join(args)
    if not sys.stdin.isatty():
        return sys.stdin.read()
    print(
        json.dumps(
            {
                "error": (
                    "Usage: python prepare_sql.py [--no-format] <file_or_sql> "
                    "OR pipe SQL via stdin"
                )
            }
        ),
        file=sys.stderr,
    )
    sys.exit(1)


def main() -> None:
    no_format = "--no-format" in sys.argv
    sql_text = _read_sql()
    if no_format:
        body = sql_text.strip()
    else:
        body = format_sql(sql_text)

    result = validate_sql(body)
    out: dict = {"formatted_sql": body, **result}
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
