---
name: structured-output
description: Structured JSON output specialist. Use when the user needs API-shaped responses, strict field names, JSON Schema validation, fixing invalid JSON, or repeatable structured data (no free-form prose as the final deliverable).
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# Structured output (JSON)

## Overview

This skill guides production of **valid JSON** that matches agreed shapes: field names, nesting, null vs omitted fields, and optional schema validation. Use it when the deliverable must be machine-readable or contract-bound.

## Instructions

### 1. Clarify the contract

- Confirm whether a **JSON Schema** (Draft 2020-12 or compatible) exists or should be drafted.
- List required vs optional fields, allowed types, and enums.
- Agree on conventions: dates as ISO 8601 strings, numbers as JSON numbers, empty arrays vs null.

### 2. Draft the payload

- Build the object in one pass; prefer explicit keys over dynamic key spam.
- Use consistent naming (e.g. `snake_case` or `camelCase`) as the user or API requires.
- Avoid trailing commas and comments inside JSON (JSON does not allow them).

### 3. Validate (bundled script)

**Parse check (always for final JSON):** run `validate_json.py` **once** per candidate string via `stdin_data`, or pass a path to a saved file as the first argument in `script_args`.

- Example (stdin): `run_skill_script(path="structured_output/validate_json.py", stdin_data="<json>")`
- Example (file under skills tree): `run_skill_script(path="structured_output/validate_json.py", script_args="path/relative/to/skills/root/file.json")`

**Schema check (when a schema file exists):** same as above, plus `script_args` including `--schema` and the schema file path (paths relative to the skills root work if the file is placed there).

- Example: `run_skill_script(path="structured_output/validate_json.py", script_args="data.json --schema schema.json")`

If validation fails, fix the JSON and run `validate_json.py` **once** on the revised string (new content, not a duplicate check).

**Do not** call `validate_json.py` twice on the **same** JSON text in the same turn.

### 4. Repair loop

If the output is invalid:

1. Read the script error (`error` for parse failures, or `schema_error` for schema validation, in the JSON output).
2. Fix the minimal issue (quotes, commas, types, missing required keys).
3. Re-run `validate_json.py` once on the fixed output.

### 5. Present to the user

- Return the **final validated JSON** in a fenced code block with language `json`.
- If no schema was used, state that only syntax was checked unless the user asked for more.

## Best practices

- Prefer a single root object or a defined top-level array; avoid ambiguous double-encoded JSON strings.
- When the user pastes broken JSON, show the corrected version after validation.
- If the user cannot provide a schema, still run a parse check before delivery.

## Supporting Scripts

| Script | Description | Usage |
|--------|-------------|--------|
| `validate_json.py` | Parses JSON; optionally validates against a JSON Schema file. Prints JSON with `valid`, summary fields, and errors. | `run_skill_script(path="structured_output/validate_json.py", stdin_data="<json>")` or `script_args="file.json"`; add `--schema schema.json` for schema validation. **At most once** per final payload per turn. |
