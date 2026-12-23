"""Input for the built-in observed-trace adapter."""

from pathlib import Path
from typing import Any

from .jsonio import InputError, load_json

State = dict[str, Any]
MAX_STATES = 10_000


def parse_states(raw: Any) -> list[State]:
    if not isinstance(raw, list) or not raw:
        raise InputError("trace must be a nonempty array of state objects")
    if len(raw) > MAX_STATES:
        raise InputError(f"trace exceeds {MAX_STATES} states")
    for index, state in enumerate(raw):
        if not isinstance(state, dict):
            raise InputError(f"trace step {index} must be an object")
    return raw


def read_states(path: Path) -> list[State]:
    raw = load_json(path)
    try:
        return parse_states(raw)
    except InputError as exc:
        raise InputError(f"{path}: {exc}") from exc
