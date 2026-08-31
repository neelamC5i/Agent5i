from pathlib import Path
from typing import Iterable, Union

from config.settings import BASE_DIR, SERVER_WORK_DIR, STATIC_ROOT


PathLike = Union[str, Path]


def _candidate_roots() -> Iterable[Path]:
    """Return the possible base directories, ordered by preference."""
    roots = [
        SERVER_WORK_DIR,
        STATIC_ROOT,
        Path(BASE_DIR) / "static",
        BASE_DIR,
    ]
    for root in roots:
        if root:
            yield Path(root)


def resolve_data_path(
    file_path: PathLike, ensure_exists: bool = False, create: bool = False
) -> Path:
    """
    Resolve a potentially relative path to the first matching candidate root.

    Args:
        file_path: Relative or absolute path.
        ensure_exists: If True, raises FileNotFoundError when no candidate exists.
        create: If True, creates parent directories for the selected path.
    """
    raw_value = str(file_path).strip() if file_path is not None else ""
    raw_prefixes = (
        "File downloaded to ",
        "Downloaded to ",
        "Saved to ",
    )
    for prefix in raw_prefixes:
        if raw_value.startswith(prefix):
            raw_value = raw_value[len(prefix):].strip()
            break

    if not raw_value or raw_value == "." or raw_value.startswith("#"):
        raise ValueError(f"File path cannot be empty or unresolved (got {raw_value!r})")

    path = Path(raw_value)

    if path.is_absolute():
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
        if ensure_exists and not path.exists():
            raise FileNotFoundError(f"No such file: {path}")
        if ensure_exists and path.is_dir():
            raise ValueError(f"Expected a file but got a directory: {path}")
        return path

    parts = path.parts
    if parts and parts[0] == "static":
        static_candidate = Path(STATIC_ROOT) / Path(*parts[1:])
        if create:
            static_candidate.parent.mkdir(parents=True, exist_ok=True)
        if static_candidate.exists():
            return static_candidate
        if ensure_exists:
            raise FileNotFoundError(f"No such file: {static_candidate}")
        return static_candidate

    candidates = []
    for root in _candidate_roots():
        candidate = root / path
        candidates.append(candidate)
        if candidate.exists() and not candidate.is_dir():
            if create:
                candidate.parent.mkdir(parents=True, exist_ok=True)
            return candidate

    selected = candidates[0]
    if create:
        selected.parent.mkdir(parents=True, exist_ok=True)
    if ensure_exists and not selected.exists():
        raise FileNotFoundError(f"No such file: {selected}")
    if ensure_exists and selected.exists() and selected.is_dir():
        raise ValueError(f"Expected a file but got a directory: {selected}")
    return selected

