"""
Skill discovery utilities for the Agent Skills specification.

Scans hub/core/skills/ for SKILL.md frontmatter to build a catalog of
available skills. Used by the filesystem tools, API views, and workflow catalog.

Follows the Agent Skills specification: https://agentskills.io/
"""

import re
import yaml
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

SKILLS_DIR = Path(__file__).parent.parent / "core" / "skills"


def _parse_frontmatter(content: str) -> Dict[str, str]:
    """Extract YAML frontmatter from a SKILL.md file."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not match:
        return {}
    try:
        return yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        return {}


def discover_skills(
    skills_dir: Path = SKILLS_DIR,
    filter_names: Optional[List[str]] = None,
) -> Dict[str, Dict[str, str]]:
    """
    Scan the skills directory and return metadata for each skill.

    Returns:
        Dict mapping directory name -> {"name": ..., "description": ..., "path": ..., "allowed_tools": ...}
    """
    skills: Dict[str, Dict[str, str]] = {}
    if not skills_dir.is_dir():
        logger.warning("Skills directory not found: %s", skills_dir)
        return skills

    for skill_dir in sorted(skills_dir.iterdir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue

        dir_name = skill_dir.name
        if filter_names is not None and dir_name not in filter_names:
            continue

        try:
            content = skill_md.read_text(encoding="utf-8")
            meta = _parse_frontmatter(content)
            if meta.get("name") and meta.get("description"):
                allowed_tools_raw = meta.get("allowed-tools", "")
                if isinstance(allowed_tools_raw, list):
                    allowed_tools = [t.strip() for t in allowed_tools_raw]
                elif isinstance(allowed_tools_raw, str) and allowed_tools_raw:
                    allowed_tools = [t.strip() for t in allowed_tools_raw.split(",")]
                else:
                    allowed_tools = []

                skills[dir_name] = {
                    "name": meta["name"],
                    "description": meta["description"],
                    "path": str(skill_md),
                    "allowed_tools": allowed_tools,
                }
        except Exception as e:
            logger.warning("Failed to read skill %s: %s", dir_name, e)

    return skills
