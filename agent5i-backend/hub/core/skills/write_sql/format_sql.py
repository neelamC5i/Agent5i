#!/usr/bin/env python3
"""
SQL formatting script for the write_sql skill.

Reformats and indents SQL using sqlparse for readability.
Accepts SQL text via a file path argument or from stdin.

Usage:
    python format_sql.py <file_path>
    echo "SELECT id,name FROM users WHERE active=1" | python format_sql.py

Output:
    The formatted SQL text printed to stdout.
"""

import sys
from pathlib import Path

try:
    import sqlparse
except ImportError:
    print("Error: sqlparse is not installed. Install with: pip install sqlparse")
    sys.exit(1)


def format_sql(sql_text: str) -> str:
    return sqlparse.format(
        sql_text,
        reindent=True,
        keyword_case="upper",
        identifier_case=None,
        indent_width=2,
        wrap_after=80,
    )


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
        print("Error: Usage: python format_sql.py <file_or_sql_text> OR pipe SQL via stdin")
        sys.exit(1)

    print(format_sql(sql_text))
