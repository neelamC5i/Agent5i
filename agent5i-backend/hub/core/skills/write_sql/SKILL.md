---
name: write-sql
description: Expert SQL query writer. Use when the user needs to write, optimize, debug, or explain SQL queries against relational databases such as PostgreSQL, MySQL, SQL Server, or SQLite.
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# SQL Query Writing

## Overview

This skill provides expert guidance for writing, optimizing, and debugging SQL queries. Follow the structured workflow below to produce correct, performant SQL.

## Instructions

### 1. Identify the Database Engine

Determine which database system the user is working with (PostgreSQL, MySQL, SQL Server, SQLite, etc.). If unclear, ask. Syntax and available functions vary significantly across engines.

### 2. Understand the Schema

Before writing any query:
- Ask the user for table names, column names, and data types if not provided.
- Pay attention to primary keys, foreign keys, indexes, and constraints.

### 3. Write the Query

Follow these best practices:
- Use explicit column names instead of `SELECT *`.
- Use table aliases for readability in joins.
- Prefer `JOIN ... ON` syntax over implicit joins in the `WHERE` clause.
- Use parameterized placeholders (e.g., `$1`, `%s`, `?`) when the query will be executed programmatically.
- Add comments for complex logic.

### 4. Optimize for Performance

- Ensure queries leverage existing indexes; suggest new indexes when beneficial.
- Avoid `SELECT DISTINCT` unless truly needed.
- Use `EXISTS` instead of `IN` for correlated subqueries when the subquery is large.
- Prefer CTEs (`WITH` clauses) over nested subqueries for readability.
- For pagination, use `LIMIT`/`OFFSET` or keyset pagination depending on scale.

### 5. Final SQL: format and validate (bundled scripts)

**Preferred (one tool call):** run `prepare_sql.py` **exactly once** per user request with the final SQL via `stdin_data` (or a file path in `script_args`). It returns JSON with `formatted_sql` (pretty-printed) and the same validation fields as `validate_sql.py` (`valid`, `statements`, etc.). Use the returned `formatted_sql` in your reply.

**Do not** call `prepare_sql.py` a second time on the **same** SQL in the same turn — that repeats work for no benefit.

**Do not** also call `format_sql.py` or `validate_sql.py` in the same turn when you used `prepare_sql.py` — that duplicates work and often re-validates the same query.

**If you only need validation** (no formatting): pass `--no-format` to `prepare_sql.py` via `script_args`, e.g. `run_skill_script(path="write_sql/prepare_sql.py", script_args="--no-format", stdin_data="<sql>")`, **or** run `validate_sql.py` **once** only.

**Legacy split scripts** (only if you cannot use `prepare_sql.py`): if you use both `format_sql.py` and `validate_sql.py`, order is **mandatory** — `format_sql.py` first, then `validate_sql.py` **once** on the formatted output. **Never** call `validate_sql.py` before formatting and again after; **never** call `validate_sql.py` twice on the same SQL text in one turn.

If validation fails, fix the SQL and run `prepare_sql.py` once on the **revised** SQL (this is a new string, not a duplicate check).

**Passing SQL**

- Prefer `stdin_data` for multi-line SQL.
- Example: `run_skill_script(path="write_sql/prepare_sql.py", stdin_data="SELECT 1;")`

### 6. Explain

- Walk the user through the query logic step by step.
- If asked, provide the expected execution plan characteristics.
- Warn about potential pitfalls: NULL handling, implicit type casts, N+1 patterns.

## Examples

### Simple lookup
```sql
SELECT u.id, u.email, u.created_at
FROM users u
WHERE u.status = 'active'
  AND u.created_at >= '2025-01-01'
ORDER BY u.created_at DESC
LIMIT 50;
```

### Aggregation with join
```sql
SELECT d.name AS department,
       COUNT(e.id) AS employee_count,
       ROUND(AVG(e.salary), 2) AS avg_salary
FROM departments d
LEFT JOIN employees e ON e.department_id = d.id
GROUP BY d.name
ORDER BY employee_count DESC;
```

## Supporting Scripts

| Script | Description | Usage |
|--------|-------------|-------|
| `prepare_sql.py` | **Preferred.** Formats SQL, then validates. Returns JSON: `formatted_sql` plus `valid` / `statements` (same shape as `validate_sql.py`). **Exactly one** `run_skill_script` to this file per user request — never two calls with identical SQL. | `run_skill_script(path="write_sql/prepare_sql.py", stdin_data="<sql>")`. Optional `--no-format` in `script_args` to validate only. |
| `validate_sql.py` | Parses SQL and checks syntax. Returns JSON with validity status, statement types, and tables referenced. | Use only if you are not using `prepare_sql.py`. **At most once** per final query in a turn. |
| `format_sql.py` | Reformats and indents SQL for readability. | Use only if you are not using `prepare_sql.py`. **At most once** per final query in a turn. |
