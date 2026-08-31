"""
Bash Tool — run shell commands via bash for agent workflows.

Executes a single bash command string and returns stdout/stderr. Commands run in
a working directory scoped to the project (default: user upload dir or repo root).
"""

import logging
import os
import subprocess
from pathlib import Path
from typing import Optional, Type

from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict, Field

from config.settings import BASE_DIR

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT = 60
MAX_OUTPUT_CHARS = 8000
USERS_ROOT = Path(BASE_DIR) / "static" / "users"


class BashToolInput(BaseModel):
    command: str = Field(
        description="The bash command to execute (e.g. 'ls -la', 'echo hello', 'wc -l file.txt')."
    )
    working_directory: Optional[str] = Field(
        default=None,
        description=(
            "Optional working directory. Relative paths are resolved from the project root. "
            "Must stay within the project directory. "
            "Defaults to static/users/{user_id}/ when a user id is set, otherwise the project root."
        ),
    )


def _resolve_working_directory(
    working_directory: Optional[str],
    user_id: str,
) -> Path:
    """Resolve and validate a working directory under the project root."""
    project_root = Path(BASE_DIR).resolve()

    if user_id and str(user_id).strip():
        default = (USERS_ROOT / str(user_id).strip()).resolve()
        default.mkdir(parents=True, exist_ok=True)
    else:
        default = project_root

    if not working_directory or not str(working_directory).strip():
        return default

    raw = Path(working_directory.strip()).expanduser()
    resolved = (project_root / raw).resolve() if not raw.is_absolute() else raw.resolve()

    try:
        resolved.relative_to(project_root)
    except ValueError:
        raise ValueError(
            f"working_directory '{working_directory}' is outside the project root."
        )

    if not resolved.exists():
        resolved.mkdir(parents=True, exist_ok=True)
    elif not resolved.is_dir():
        raise ValueError(f"working_directory '{working_directory}' is not a directory.")

    return resolved


def _format_output(result: subprocess.CompletedProcess) -> str:
    parts = []
    if result.stdout:
        parts.append(result.stdout.rstrip())
    if result.stderr:
        parts.append(f"[stderr]\n{result.stderr.rstrip()}")
    if result.returncode != 0:
        parts.append(f"[exit code: {result.returncode}]")
    text = "\n".join(parts) if parts else "(no output)"
    if len(text) > MAX_OUTPUT_CHARS:
        return text[:MAX_OUTPUT_CHARS] + f"\n... (truncated at {MAX_OUTPUT_CHARS} chars)"
    return text


class BashTool(BaseTool):
    """Execute bash shell commands and return their output."""

    name: str = "bash"
    description: str = (
        "Run a bash shell command and return stdout/stderr. "
        "Use for file operations, CLI utilities, pipelines, and scripting tasks "
        "that are easier in the shell than in Python. "
        "Input: 'command' (required bash command string) and optional 'working_directory'. "
        "Commands run with a 60 second timeout; output is capped at 8000 characters."
    )
    args_schema: Type[BaseModel] = BashToolInput
    user_id: str = ""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _run(self, command: str, working_directory: Optional[str] = None) -> str:
        if not command or not str(command).strip():
            return "Error: empty command"

        try:
            cwd = _resolve_working_directory(working_directory, self.user_id)
        except ValueError as e:
            return f"Error: {e}"

        logger.info("bash tool: cwd=%s command=%r", cwd, command[:200])

        try:
            result = subprocess.run(
                ["/bin/bash", "-c", command],
                capture_output=True,
                text=True,
                timeout=DEFAULT_TIMEOUT,
                cwd=str(cwd),
                env=os.environ.copy(),
            )
            return _format_output(result)
        except subprocess.TimeoutExpired:
            return f"Error: command timed out after {DEFAULT_TIMEOUT}s."
        except FileNotFoundError:
            return "Error: /bin/bash not found on this system."
        except Exception as e:
            logger.exception("bash tool failed")
            return f"Error: {e}"

    async def _arun(self, command: str, working_directory: Optional[str] = None) -> str:
        return self._run(command, working_directory)
