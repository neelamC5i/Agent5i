#!/usr/bin/env python3
"""
Source summarization script for the web_research skill.

Reads a JSON array of search result objects from stdin, deduplicates by URL,
groups by domain, and outputs a structured markdown summary to stdout.

Usage:
    echo '[{"url": "...", "title": "...", "snippet": "..."}]' | python summarize_sources.py

Each input object should have at minimum:
    - url (required)
    - title (optional)
    - snippet (optional)

Output: Markdown-formatted summary grouped by domain, deduplicated.
"""

import json
import sys
from collections import defaultdict
from urllib.parse import urlparse


def _extract_domain(url: str) -> str:
    try:
        parsed = urlparse(url)
        domain = parsed.netloc or parsed.path
        if domain.startswith("www."):
            domain = domain[4:]
        return domain
    except Exception:
        return "unknown"


def summarize_sources(sources: list) -> str:
    seen_urls = set()
    by_domain = defaultdict(list)

    for src in sources:
        url = src.get("url", "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        domain = _extract_domain(url)
        by_domain[domain].append({
            "url": url,
            "title": src.get("title", "").strip() or url,
            "snippet": src.get("snippet", "").strip(),
        })

    if not by_domain:
        return "No sources to summarize."

    sorted_domains = sorted(by_domain.keys(), key=lambda d: (-len(by_domain[d]), d))

    lines = [f"# Source Summary ({len(seen_urls)} unique sources)\n"]
    for domain in sorted_domains:
        entries = by_domain[domain]
        lines.append(f"## {domain} ({len(entries)} result{'s' if len(entries) != 1 else ''})\n")
        for entry in entries:
            lines.append(f"- **[{entry['title']}]({entry['url']})**")
            if entry["snippet"]:
                lines.append(f"  {entry['snippet']}")
            lines.append("")

    return "\n".join(lines)


if __name__ == "__main__":
    if not sys.stdin.isatty():
        raw = sys.stdin.read()
    elif len(sys.argv) > 1:
        from pathlib import Path
        path = Path(sys.argv[1])
        if path.is_file():
            raw = path.read_text(encoding="utf-8")
        else:
            print("Error: File not found:", sys.argv[1])
            sys.exit(1)
    else:
        print("Error: Pipe JSON array via stdin or provide a file path argument.")
        sys.exit(1)

    try:
        sources = json.loads(raw)
        if not isinstance(sources, list):
            print("Error: Input must be a JSON array of source objects.")
            sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON input: {e}")
        sys.exit(1)

    print(summarize_sources(sources))
