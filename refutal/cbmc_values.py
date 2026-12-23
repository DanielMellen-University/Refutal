"""Bound and preserve structured CBMC values for portable evidence."""

import math
from typing import Any

from .jsonio import InputError, MAX_INTEGER_DIGITS

_MAX_VALUE_DEPTH = 8
_MAX_VALUE_ITEMS = 64
_MAX_VALUE_TEXT = 1024


def evidence_value(raw: Any, depth: int = 0) -> Any:
    if depth > _MAX_VALUE_DEPTH:
        raise InputError("CBMC trace value nesting exceeds the evidence limit")
    if raw is None or type(raw) is bool:
        return raw
    if type(raw) is int and -10**MAX_INTEGER_DIGITS < raw < 10**MAX_INTEGER_DIGITS:
        return raw
    if type(raw) is float and math.isfinite(raw):
        return raw
    if isinstance(raw, str) and len(raw) <= _MAX_VALUE_TEXT:
        return raw
    if isinstance(raw, list) and len(raw) <= _MAX_VALUE_ITEMS:
        return [evidence_value(value, depth + 1) for value in raw]
    if isinstance(raw, dict) and len(raw) <= _MAX_VALUE_ITEMS:
        if all(isinstance(key, str) and len(key) <= _MAX_VALUE_TEXT for key in raw):
            return {key: evidence_value(value, depth + 1) for key, value in raw.items()}
    raise InputError("CBMC trace value exceeds the evidence limit or has an unsupported type")
