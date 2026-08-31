"""
Skill filesystem tools: read, list, and execute files within the skills directory.

Gives the agent a sandboxed filesystem interface scoped to hub/core/skills/.
The agent uses these tools to browse skill directories, read SKILL.md and
supporting files, and run bundled Python scripts.

Each tool is filtered to only the skills assigned to the agent via the
``allowed_skills`` list (e.g. ["web_research"]).  Paths outside those
top-level skill directories are rejected.
"""

import logging
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from langchain_core.tools import BaseTool
from pydantic import ConfigDict

from config.settings import BASE_DIR

logger = logging.getLogger(__name__)

SKILLS_DIR = Path(__file__).parent.parent / "skills"
USERS_ROOT = Path(BASE_DIR) / "static" / "users"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB per Agent Skills spec
SCRIPT_TIMEOUT = 60  # seconds


def _resolve_safe(skills_root: Path, relative_path: str) -> Optional[Path]:
    """Resolve a relative path against the skills root, rejecting traversal."""
    try:
        resolved = (skills_root / relative_path).resolve()
        if not str(resolved).startswith(str(skills_root.resolve())):
            return None
        return resolved
    except (ValueError, OSError):
        return None


def _user_upload_dir(user_id: str) -> Optional[Path]:
    """Directory for uploaded user files (static/users/{user_id}/)."""
    if not (user_id and str(user_id).strip()):
        return None
    return USERS_ROOT / str(user_id).strip()


def _resolve_script_arg_path(arg: str, cwd: Path, user_upload_root: Optional[Path]) -> str:
    """
    Resolve a positional path for bundled scripts.

    Scripts run with cwd=skills; uploaded files live under static/users/{user_id}/.
    Relative paths must not be looked up only against cwd, or basename-only uploads fail.
    """
    if not arg or not arg.strip():
        return arg
    p = Path(arg)
    try:
        if p.is_absolute():
            return str(p) if p.is_file() else arg
    except OSError:
        return arg

    try:
        under_cwd = (cwd / p).resolve()
        if under_cwd.is_file() and str(under_cwd).startswith(str(cwd.resolve()) + os.sep):
            return str(under_cwd)
    except OSError:
        pass

    if user_upload_root is not None:
        try:
            ur = user_upload_root.resolve()
            for rel in (p, Path(p.name)):
                try:
                    cand = (ur / rel).resolve()
                except OSError:
                    continue
                try:
                    if not cand.is_relative_to(ur):
                        continue
                except (ValueError, AttributeError):
                    # Py < 3.9 fallback
                    if not str(cand).startswith(str(ur) + os.sep):
                        continue
                if cand.is_file():
                    return str(cand)
        except OSError:
            pass

    return arg


def _parse_script_args(
    script_args: str,
    cwd: Path,
    user_upload_root: Optional[Path] = None,
) -> List[str]:
    """
    Split script_args for subprocess argv.

    Uses shlex so quoted paths with spaces work. If the model omits quotes,
    plain ``str.split()`` would break paths; we recover by joining tokens when
    no argument looks like a flag (``-``) and the joined string exists as a
    path relative to cwd, under the user's upload directory, or as given.
    """
    s = script_args.strip()
    if not s:
        return []
    try:
        parts = shlex.split(s)
    except ValueError:
        return [_resolve_script_arg_path(s, cwd, user_upload_root)]

    if len(parts) <= 1:
        if not parts:
            return []
        return [_resolve_script_arg_path(parts[0], cwd, user_upload_root)]

    # Intentional multi-arg: e.g. ``--schema foo.json``, ``-o out.json``
    # Standalone ``-`` is not treated as a flag (avoids breaking ``a - b.json``).
    def _looks_like_flag_token(p: str) -> bool:
        if p.startswith("--"):
            return True
        return len(p) > 1 and p.startswith("-")

    if any(_looks_like_flag_token(p) for p in parts):
        return parts

    merged = " ".join(parts)
    candidates = [cwd / merged, Path(merged).expanduser()]
    if user_upload_root is not None:
        ur = user_upload_root.resolve()
        try:
            for rel in (Path(merged), Path(Path(merged).name)):
                try:
                    c = (ur / rel).resolve()
                except OSError:
                    continue
                try:
                    if c.is_relative_to(ur) and c.is_file():
                        return [str(c)]
                except AttributeError:
                    if str(c).startswith(str(ur) + os.sep) and c.is_file():
                        return [str(c)]
        except OSError:
            pass
    for c in candidates:
        try:
            if c.is_file():
                return [str(c.resolve())]
        except OSError:
            continue

    return parts


def _check_allowed(skills_root: Path, resolved: Path, allowed_skills: List[str]) -> Optional[str]:
    """Return an error string if the path is outside the allowed skill dirs, else None."""
    if not allowed_skills:
        return None
    try:
        rel = resolved.relative_to(skills_root.resolve())
        top_dir = rel.parts[0] if rel.parts else None
    except ValueError:
        return "Path is outside the skills directory."
    if top_dir not in allowed_skills:
        allowed = ", ".join(allowed_skills)
        return f"Skill '{top_dir}' is not assigned to this agent. Allowed: {allowed}"
    return None


class SkillReadFileTool(BaseTool):
    """Read a file from the skills directory."""

    name: str = "read_skill_file"
    description: str = (
        "Read the contents of a file inside the skills directory. "
        "Input: a path relative to the skills root "
        "(e.g. 'write_sql/SKILL.md' or 'data_analysis/profile_data.py'). "
        "Returns the file content as text."
    )
    skills_root: str = str(SKILLS_DIR)
    allowed_skills: List[str] = []

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _run(self, path: str) -> str:
        root = Path(self.skills_root)
        resolved = _resolve_safe(root, path.strip())
        if resolved is None:
            return f"Error: invalid path '{path}'. Must be relative to the skills directory."

        err = _check_allowed(root, resolved, self.allowed_skills)
        if err:
            return f"Error: {err}"

        if not resolved.is_file():
            return f"Error: '{path}' is not a file or does not exist."

        if resolved.stat().st_size > MAX_FILE_SIZE:
            return f"Error: '{path}' exceeds the 10 MB size limit."

        try:
            return resolved.read_text(encoding="utf-8")
        except Exception as e:
            return f"Error reading '{path}': {e}"

    async def _arun(self, path: str) -> str:
        return self._run(path)


class SkillListDirectoryTool(BaseTool):
    """List files and subdirectories inside the skills directory."""

    name: str = "list_skill_directory"
    description: str = (
        "List files and subdirectories inside the skills directory. "
        "Input: a path relative to the skills root "
        "(e.g. 'write_sql/' or '' for the root). "
        "Returns a listing with [dir] and [file] indicators."
    )
    skills_root: str = str(SKILLS_DIR)
    allowed_skills: List[str] = []

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _run(self, path: str = "") -> str:
        root = Path(self.skills_root)
        is_root_listing = not path.strip()
        target = _resolve_safe(root, path.strip()) if not is_root_listing else root.resolve()
        if target is None:
            return f"Error: invalid path '{path}'. Must be relative to the skills directory."

        if not is_root_listing:
            err = _check_allowed(root, target, self.allowed_skills)
            if err:
                return f"Error: {err}"

        if not target.is_dir():
            return f"Error: '{path}' is not a directory or does not exist."

        try:
            entries = sorted(target.iterdir())
            if self.allowed_skills and is_root_listing:
                entries = [e for e in entries if e.name in self.allowed_skills]

            if not entries:
                return f"Directory '{path or '/'}' is empty."

            lines = []
            for entry in entries:
                indicator = "[dir] " if entry.is_dir() else "[file]"
                rel = entry.relative_to(root.resolve())
                lines.append(f"  {indicator} {rel}")
            return "\n".join(lines)
        except Exception as e:
            return f"Error listing '{path}': {e}"

    async def _arun(self, path: str = "") -> str:
        return self._run(path)


class SkillRunScriptTool(BaseTool):
    """Execute a Python script bundled inside the skills directory."""

    name: str = "run_skill_script"
    description: str = (
        "Run a Python script from the skills directory. "
        "Input: 'path' (relative to skills root, e.g. 'data_analysis/profile_data.py'), "
        "optional 'script_args' (arguments for the script: use shell-style quoting for "
        "paths with spaces, e.g. \\\"my file.json\\\" or 'my file.json'), "
        "and optional 'stdin_data' (text piped to the script's stdin, "
        "e.g. a JSON array for scripts that read from stdin). "
        "File paths in script_args are resolved against the skills cwd and, when a user id "
        "is present, against static/users/{user_id}/ for UI-uploaded files (basename or relative path). "
        "Only .py files inside the skills directory are allowed. "
        "Returns the script's stdout/stderr output."
    )
    skills_root: str = str(SKILLS_DIR)
    allowed_skills: List[str] = []
    user_id: str = ""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _run(self, path: str, script_args: str = "", stdin_data: str = "") -> str:
        root = Path(self.skills_root)
        user_upload_root = _user_upload_dir(self.user_id)
        resolved = _resolve_safe(root, path.strip())
        if resolved is None:
            return f"Error: invalid path '{path}'. Must be relative to the skills directory."

        err = _check_allowed(root, resolved, self.allowed_skills)
        if err:
            return f"Error: {err}"

        if not resolved.is_file():
            return f"Error: '{path}' is not a file or does not exist."

        if resolved.suffix != ".py":
            return f"Error: only .py files can be executed. Got '{resolved.suffix}'."

        cmd = [sys.executable, str(resolved)]
        if script_args and script_args.strip():
            cmd.extend(
                _parse_script_args(
                    script_args,
                    cwd=root.resolve(),
                    user_upload_root=user_upload_root,
                )
            )

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=SCRIPT_TIMEOUT,
                cwd=str(root),
                input=stdin_data if stdin_data else None,
            )
            output_parts = []
            if result.stdout:
                output_parts.append(result.stdout)
            if result.stderr:
                output_parts.append(f"[stderr]\n{result.stderr}")
            if result.returncode != 0:
                output_parts.append(f"[exit code: {result.returncode}]")

            return "\n".join(output_parts) if output_parts else "(no output)"
        except subprocess.TimeoutExpired:
            return f"Error: script '{path}' timed out after {SCRIPT_TIMEOUT}s."
        except Exception as e:
            return f"Error running '{path}': {e}"

    async def _arun(self, path: str, script_args: str = "", stdin_data: str = "") -> str:
        return self._run(path, script_args, stdin_data)
