---
name: technical-writing
description: Technical writing specialist. Use when the user needs clear internal documentation—runbooks, ADRs, README sections, API notes, onboarding guides, postmortems, or structured explanations for mixed technical audiences.
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# Technical writing

## Overview

This skill helps produce documentation that is **scannable, accurate, and appropriately detailed**: readers can find what they need quickly and trust that procedures match reality.

## Instructions

### 1. Identify audience and intent

- **Audience:** new hire, on-call engineer, API consumer, or leadership summary.
- **Intent:** learn, execute a procedure, decide (ADR), or audit (what happened).

Adjust vocabulary and depth: fewer acronyms for broader audiences; precise terms for operators.

### 2. Choose a shape

| Doc type | Typical sections |
|----------|------------------|
| **Runbook** | When to use, prerequisites, steps, rollback, escalation, owner |
| **ADR** | Context, decision, options considered, consequences |
| **README / how-to** | Goal, prerequisites, commands, troubleshooting |
| **Postmortem** | Timeline, impact, root cause, what went well, action items |

### 3. Structure the body

- Use a **short summary** (2–4 sentences) at the top for anything longer than one screen.
- Use **numbered steps** for procedures; **bullets** for reference lists.
- Put **warnings and prerequisites** before the steps that depend on them.

### 4. Write for clarity

- Prefer **active voice** for procedures (“Run the migration,” not “The migration should be run”).
- One main idea per paragraph; keep sentences short when describing risk or safety.
- Define terms on first use if the audience might not know them.

### 5. Accuracy and maintenance

- Distinguish **fact** from **assumption**; label assumptions explicitly.
- Include **version or date** when commands or APIs drift (e.g. “Tested with v2.1”).
- Call out **what is out of scope** so readers do not expect missing sections.

## Best practices

- Link to canonical sources (tickets, dashboards) instead of duplicating volatile numbers.
- For on-call docs, optimize for **3 a.m. cognition**: minimal prose, maximal signal.
- Avoid marketing tone in internal runbooks; favor direct instructions.
