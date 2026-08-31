---
name: web-research
description: Web research specialist. Use when the user needs to find, verify, or compile information from the internet, including current events, competitor analysis, market research, or fact-checking.
allowed-tools: read_skill_file, list_skill_directory, run_skill_script
---

# Web Research

## Overview

This skill provides a structured methodology for conducting thorough web research. It covers search strategy, source evaluation, information synthesis, and citation management.

## Instructions

### 1. Clarify the Research Objective

Before searching:
- Identify the specific question or topic the user needs researched.
- Determine the scope: broad overview vs. deep dive on a narrow topic.
- Ask about time constraints (e.g., only recent information, historical context needed).
- Understand the intended use (decision-making, report writing, fact-checking).

### 2. Plan the Search Strategy

- Break complex questions into 2-4 focused sub-queries.
- Use specific, targeted search terms rather than broad phrases.
- Check your available tool list for any search or crawling tools and use them for live web searches.
- If you have NO search or crawling tools available, rely on your training knowledge and be transparent about it: tell the user you cannot access live web data and that your answers are based on your training cutoff.

### 3. Evaluate Sources

For each source, assess:
- **Authority**: Is the author/organization credible?
- **Currency**: Is the information up to date?
- **Relevance**: Does it directly address the research question?
- **Accuracy**: Can the claims be corroborated by other sources?
- Prefer primary sources over secondary sources when possible.

### 4. Synthesize Information

- Cross-reference facts across multiple sources.
- Identify areas of consensus and disagreement.
- Organize findings thematically, not source-by-source.
- Distinguish between established facts, expert opinions, and speculation.
- When you have collected multiple sources, use the bundled `summarize_sources.py` script to deduplicate by URL and group by domain. Provide a JSON array of `{"url", "title", "snippet"}` objects via the `stdin_data` parameter: `run_skill_script("web_research/summarize_sources.py", stdin_data="<json_array_string>")`. Alternatively, pass a file path as `script_args`.

### 5. Present Findings

- Lead with the most important findings.
- Provide a structured summary with clear headings.
- Include source URLs for all key claims (when sourced from live search).
- Flag any gaps in available information.

## Best Practices

- Use at least 3 independent sources to verify important claims.
- Note the date of each source to assess timeliness.
- Be transparent about what could not be found or verified.
- Avoid presenting search snippets as complete answers; always dig deeper.

## Supporting Scripts

| Script | Description | Usage |
|--------|-------------|-------|
| `summarize_sources.py` | Deduplicates search results by URL, groups by domain, and outputs a structured markdown summary. Accepts a JSON array of `{"url", "title", "snippet"}` objects via `stdin_data` or a file path argument. | `run_skill_script("web_research/summarize_sources.py", stdin_data="<json_array>")` or `run_skill_script("web_research/summarize_sources.py", script_args="<json_file_path>")` |
