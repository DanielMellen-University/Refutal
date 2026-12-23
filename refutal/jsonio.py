"""Read bounded UTF-8 JSON inputs with useful error messages."""

import json
import math
from pathlib import Path
from typing import Any

MAX_DOCUMENT_BYTES = 8 * 1024 * 1024
MAX_INTEGER_DIGITS = 100


class InputError(ValueError):
    """User-facing invalid input, separate from an invariant violation."""


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def _nonfinite(value: str) -> float:
    raise InputError(f"non-finite JSON number {value!r}")


def _finite_float(value: str) -> float:
    parsed = float(value)
    return parsed if math.isfinite(parsed) else _nonfinite(value)


def _bounded_int(value: str) -> int:
    if len(value.lstrip("-")) > MAX_INTEGER_DIGITS:
        raise InputError(f"integer exceeds {MAX_INTEGER_DIGITS} digits")
    return int(value)


def read_document(path: Path) -> bytes:
    try:
        if not path.is_file():
            raise InputError("expected a regular file")
        with path.open("rb") as source:
            data = source.read(MAX_DOCUMENT_BYTES + 1)
        if len(data) > MAX_DOCUMENT_BYTES:
            raise InputError(f"document exceeds {MAX_DOCUMENT_BYTES} bytes")
        return data
    except (OSError, ValueError) as exc:
        raise InputError(f"{path}: {exc}") from exc


def load_json(path: Path) -> Any:
    data = read_document(path)
    try:
        return decode_json(data)
    except (OSError, ValueError, RecursionError) as exc:
        raise InputError(f"{path}: {exc}") from exc


def decode_json(data: bytes) -> Any:
    """Enforce the portable JSON reader's limits on a complete document."""
    if len(data) > MAX_DOCUMENT_BYTES:
        raise InputError(f"document exceeds {MAX_DOCUMENT_BYTES} bytes")
    return json.loads(
        data.decode("utf-8"),
        object_pairs_hook=_no_duplicate_keys,
        parse_constant=_nonfinite,
        parse_float=_finite_float,
        parse_int=_bounded_int,
    )
