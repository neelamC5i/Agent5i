#!/usr/bin/env python3
"""
Validate JSON text and optionally check against a JSON Schema file.

Usage:
  echo '{"a":1}' | python validate_json.py
  python validate_json.py path/to/data.json
  python validate_json.py path/to/data.json --schema path/to/schema.json
  python validate_json.py --schema path/to/schema.json   # data from stdin

Output (JSON on stdout): includes valid, parse_ok, a small summary (json_type, keys for objects),
and when --schema is used, schema_ok or schema_error.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


def _parse_args() -> tuple[Path | None, list[str]]:
    argv = sys.argv[1:]
    schema_path: Path | None = None
    rest: list[str] = []
    i = 0
    while i < len(argv):
        if argv[i] == "--schema" and i + 1 < len(argv):
            schema_path = Path(argv[i + 1])
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    return schema_path, rest


def _read_text(rest: list[str]) -> str:
    if rest:
        path = Path(rest[0])
        if path.is_file():
            return path.read_text(encoding="utf-8")
        return " ".join(rest)
    if not sys.stdin.isatty():
        return sys.stdin.read()
    return ""


def _summarize(instance: Any) -> dict[str, Any]:
    if instance is None:
        return {"json_type": "null"}
    if isinstance(instance, bool):
        return {"json_type": "boolean"}
    if isinstance(instance, (int, float)):
        return {"json_type": "number"}
    if isinstance(instance, str):
        return {"json_type": "string", "length": len(instance)}
    if isinstance(instance, list):
        return {"json_type": "array", "length": len(instance)}
    if isinstance(instance, dict):
        keys = list(instance.keys())[:50]
        return {"json_type": "object", "key_count": len(instance), "keys": keys}
    return {"json_type": type(instance).__name__}


def main() -> None:
    schema_file, rest = _parse_args()
    text = _read_text(rest).strip()
    out: dict[str, Any] = {"valid": False}

    if not text:
        out["error"] = "No JSON input (provide stdin or a file path as first argument)."
        print(json.dumps(out, indent=2))
        sys.exit(1)

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as e:
        out["error"] = f"JSON parse error: {e}"
        print(json.dumps(out, indent=2))
        sys.exit(1)

    out["valid"] = True
    out["parse_ok"] = True
    out.update(_summarize(parsed))

    if schema_file:
        if not schema_file.is_file():
            out["valid"] = False
            out["schema_ok"] = False
            out["schema_error"] = f"Schema file not found: {schema_file}"
            print(json.dumps(out, indent=2))
            sys.exit(1)
        try:
            schema = json.loads(schema_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            out["valid"] = False
            out["schema_ok"] = False
            out["schema_error"] = f"Invalid schema JSON: {e}"
            print(json.dumps(out, indent=2))
            sys.exit(1)

        validator = Draft202012Validator(schema)
        errors = sorted(validator.iter_errors(parsed), key=lambda e: list(e.path))
        if errors:
            err = errors[0]
            out["valid"] = False
            out["schema_ok"] = False
            out["schema_error"] = err.message
            out["schema_path"] = [str(p) for p in err.path]
            print(json.dumps(out, indent=2))
            sys.exit(1)
        out["schema_ok"] = True

    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
