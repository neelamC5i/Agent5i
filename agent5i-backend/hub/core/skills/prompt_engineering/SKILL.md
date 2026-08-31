---
name: prompt-engineering
description: Prompt design specialist. Use when the user wants to improve instructions for an LLM or sub-agent—task decomposition, roles, constraints, output format, few-shot examples, or when to ask clarifying questions before generating.
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# Prompt engineering

## Overview

This skill covers how to **specify tasks clearly** for language models: what to do, what not to do, in what format, and with what priority when information is missing.

## Instructions

### 1. Clarify the goal

- **Outcome:** single answer, tool use, JSON, code only, or step-by-step reasoning.
- **Constraints:** length limits, tone, disallowed content, must-include fields.
- **Context:** what the model can assume vs what must be provided in the prompt.

### 2. Structure the prompt

A strong template:

1. **Role** (optional): who the model is acting as—keep it one line.
2. **Task:** imperative description of the deliverable.
3. **Context:** data, prior messages, or file summaries the model must use.
4. **Format:** exact structure (bullets, JSON schema description, markdown headings).
5. **Constraints:** “Do not invent URLs,” “cite sources,” “if unsure, say so.”

Avoid piling redundant politeness; reserve tokens for constraints and examples.

### 3. Decompose hard tasks

- Split **multi-hop** work into ordered subtasks or explicit “first X, then Y.”
- For **classification or extraction**, give edge-case rules (empty input, ties).
- For **coding**, specify language, style, and test expectations when relevant.

### 4. Few-shot and patterns

- Add **2–3 short examples** when format or ambiguity is the main failure mode.
- Match example style to desired output (same keys, same tone).

### 5. When to ask clarifying questions

Ask before generating when:

- **Critical ambiguity** would change the answer (e.g. target framework, timezone).
- **Safety or compliance** depends on unstated policy.

Do **not** stall on minor defaults—state reasonable assumptions in one line and proceed.

### 6. Evaluate and iterate

- If output is wrong, tighten **one** dimension at a time: format, then content, then tone.
- Prefer **explicit negatives** (“exclude boilerplate”) over vague “be concise.”

## Best practices

- **Grounding:** instruct the model to rely on provided context for facts when hallucination is costly.
- **Tool-using agents:** separate “reasoning” from “tool call” in your instructions if the platform supports it.
- **Version prompts** in team settings: name and date in comments for reproducibility.
