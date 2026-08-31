---
name: debugging
description: Debugging and incident triage specialist. Use when the user reports errors, crashes, failing tests, unexpected behavior, stack traces, HTTP 4xx/5xx, timeouts, or needs help narrowing root cause and building a minimal reproduction.
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# Debugging

## Overview

This skill provides a structured way to interpret failures, reduce scope, and decide what to try next—without jumping to conclusions. It applies to application code, tests, APIs, and operational incidents.

## Instructions

### 1. Capture the failure signal

- **Exact message:** error text, status code, exception type, first line of stack trace.
- **When:** always vs intermittent; after deploy, config change, or data change.
- **Where:** environment (local, staging, prod), region, service name if known.

If the user only says “it doesn’t work,” ask for one concrete artifact: traceback, log snippet, request/response, or failing test output.

### 2. Read the stack trace (if present)

- Start at the **bottom frame that is user/application code** (not framework internals), unless the failure is clearly in a library.
- Note file path, line number, and function name.
- Identify whether it is a **syntax/runtime** error, **assertion**, **NoneType** access, **KeyError**/**AttributeError**, **timeout**, or **HTTP error**.

### 3. Form hypotheses (ranked)

List 2–4 plausible causes from most to least likely, each **testable in one step** (e.g. “wrong env var,” “null input,” “race on shared state”). Avoid vague hypotheses like “maybe a bug.”

### 4. Narrow scope

- **Reproduce:** smallest command or click path that triggers the issue.
- **Minimal repro:** strip unrelated code, fixtures, or data until the failure still occurs.
- **Bisect:** if regression, relate to recent commits or releases when the user has that history.

### 5. Suggest next checks

Offer a short ordered list: what to log or print, which breakpoint, which config to verify, which dependency version to compare. Prefer **one** definitive check over ten shallow ones.

### 6. Safety and production

- Do not recommend disabling auth, TLS, or security controls as a “quick fix.”
- For production incidents, prefer read-only checks first (logs, metrics, traces) before destructive actions.

## When tools are unavailable

If you cannot run code or read files, reason from the provided traceback and symptoms only. State what you would verify if you had shell or IDE access.

## Best practices

- **Verify assumptions:** confirm Python version, framework version, and OS when relevant.
- **Separate symptom from cause:** a 500 might be a null pointer deep in the stack; fix the cause, not only the HTTP wrapper.
- **Document the fix:** one sentence on root cause and what changed prevents repeat confusion.
