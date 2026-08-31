"""List and manage files under static/users/{user_id}/ on the app server."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.upload_utils import user_upload_dir


def user_workspace_root(user_id: int) -> Path:
    return user_upload_dir(user_id).resolve()


def resolve_workspace_path(user_id: int, relative_path: str = "") -> Path:
    """
    Resolve a path relative to static/users/{user_id}/.
    Raises ValueError if the path escapes the user directory or is invalid.
    """
    user_root = user_workspace_root(user_id)
    user_root.mkdir(parents=True, exist_ok=True)

    raw = (relative_path or "").strip().replace("\\", "/")
    while raw.startswith("./"):
        raw = raw[2:]
    raw = raw.strip("/")

    for prefix in ("static/users/", "users/", "static/"):
        prefix_with_id = f"{prefix}{user_id}/"
        if raw.startswith(prefix_with_id):
            raw = raw[len(prefix_with_id) :]
            break

    target = (user_root / raw).resolve() if raw else user_root.resolve()

    try:
        target.relative_to(user_root)
    except ValueError as exc:
        raise ValueError("Path not allowed") from exc

    return target


def _iso_mtime(path: Path) -> str:
    ts = path.stat().st_mtime
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def list_workspace(user_id: int, relative_path: str = "") -> dict[str, Any]:
    """List files and subdirectories in the user's workspace folder."""
    user_root = user_workspace_root(user_id)
    current = resolve_workspace_path(user_id, relative_path)

    if not current.exists():
        raise FileNotFoundError("Folder not found")
    if not current.is_dir():
        raise ValueError("Path is not a directory")

    rel_prefix = current.relative_to(user_root).as_posix()
    display_path = "" if rel_prefix == "." else rel_prefix

    files: list[dict[str, Any]] = []
    directories: list[dict[str, Any]] = []

    for entry in sorted(current.iterdir(), key=lambda p: p.name.lower()):
        if entry.name.startswith("."):
            continue
        rel = entry.relative_to(user_root).as_posix()
        if entry.is_dir():
            directories.append({"name": entry.name, "relative_path": rel})
        elif entry.is_file():
            stat = entry.stat()
            files.append(
                {
                    "name": entry.name,
                    "relative_path": rel,
                    "size": stat.st_size,
                    "last_modified": _iso_mtime(entry),
                }
            )

    return {
        "user_id": user_id,
        "root": f"static/users/{user_id}",
        "path": display_path,
        "files": files,
        "directories": directories,
    }


def delete_workspace_file(user_id: int, relative_path: str) -> None:
    """Delete a single file under the user's workspace."""
    if not relative_path or not str(relative_path).strip():
        raise ValueError("relative_path is required")

    target = resolve_workspace_path(user_id, relative_path)
    if not target.exists():
        raise FileNotFoundError("File not found")
    if target.is_dir():
        raise ValueError("Cannot delete a directory")
    if not target.is_file():
        raise ValueError("Not a file")

    target.unlink()
