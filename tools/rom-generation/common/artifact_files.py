"""Reading inputs and writing outputs, the same way in every ROM-generation tool.

Outputs follow the shared README, section 15: UTF-8, LF line endings, one trailing newline, JSON
indented by two spaces with keys in construction order and non-ASCII characters written directly;
and a run first deletes the outputs it is about to write. Readers raise the calling tool's own
failure exception, so each tool reports a problem as it reports any other: a tool binds that
exception once, for example ``read_json = partial(artifact_files.read_json, failure=GenerationFailure)``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any


def resolve_from_repo(root: Path, path: Path) -> Path:
    """Resolve a relative path from the repository root."""
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def read_text(path: Path, what: str = "input", *, failure: type[Exception]) -> str:
    """Read a UTF-8 file; `what` names it in messages ("input", "source")."""
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise failure(f"Required {what} does not exist: {path}") from error
    except UnicodeDecodeError as error:
        raise failure(f"{what.capitalize()} is not valid UTF-8: {path}") from error
    except OSError as error:
        raise failure(f"Unable to read {what} {path}: {error}") from error


def read_json(path: Path, optional: bool = False, *, failure: type[Exception]) -> dict[str, Any] | None:
    """Read a JSON object. An optional file that is missing or blank gives None; any other problem
    raises `failure`."""
    if optional and not path.exists():
        return None
    text = read_text(path, failure=failure)
    if optional and not text.strip():
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise failure(f"Input is not valid JSON: {path}: line {error.lineno}, column {error.colno}: "
                      f"{error.msg}") from error
    if not isinstance(data, dict):
        raise failure(f"Input root must be a JSON object: {path}")
    return data


def serialize_json(data: dict[str, Any]) -> str:
    """JSON in the shared output format (README section 15.1), with a trailing newline."""
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def write_text(path: Path, text: str) -> None:
    """Write UTF-8 text with LF line endings, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def remove_previous_outputs(outputs: Sequence[Path], inputs: Sequence[Path]) -> None:
    """Delete the outputs a run is about to write, so none outlives it (README section 15.2).
    Raises ValueError, deleting nothing, if an output path is also an input or is a directory."""
    for path in outputs:
        if path in inputs:
            raise ValueError(f"Output path is also an input: {path}")
        if path.is_dir():
            raise ValueError(f"Output path is a directory: {path}")
    for path in outputs:
        path.unlink(missing_ok=True)
