"""Extract only bounded bytes from one recognized Kani playback print block."""

import re
from typing import Any

from .jsonio import InputError
from .kani_options import harness_name
from .kani_properties import KaniProperty

MAX_CONCRETE_GROUPS = 64
MAX_CONCRETE_BYTES = 2048
_VECTOR = re.compile(r"vec!\[((?:[0-9]{1,3}(?:, [0-9]{1,3})*)?)\],", re.ASCII)


def concrete_values(raw: Any) -> tuple[tuple[int, ...], ...] | None:
    if raw is None:
        return None
    if not isinstance(raw, list) or len(raw) > MAX_CONCRETE_GROUPS:
        raise InputError("invalid Kani concrete byte groups")
    result = []
    count = 0
    for row in raw:
        if not isinstance(row, list) or len(row) > MAX_CONCRETE_BYTES:
            raise InputError("invalid Kani concrete byte vector")
        if any(type(value) is not int or not 0 <= value <= 255 for value in row):
            raise InputError("Kani concrete vectors must contain only byte values")
        count += len(row)
        if count > MAX_CONCRETE_BYTES:
            raise InputError("Kani concrete values exceed the byte limit")
        result.append(tuple(row))
    return tuple(result)


def extract_concrete(stdout: str, name: str, failure: KaniProperty) -> tuple[tuple[int, ...], ...] | None:
    identifier = harness_name(name)
    if not failure.trace_available:
        return None
    lines = stdout.splitlines()
    marker = f"Concrete playback unit test for `{identifier}`:"
    headings = [i for i, line in enumerate(lines) if line.strip() == marker]
    if len(headings) != 1:
        return None
    index = headings[0]
    if lines[index + 1:index + 2] != ["```"]:
        return None
    end = next((i for i in range(index + 2, min(index + 220, len(lines))) if lines[i] == "```"), None)
    if end is None:
        return None
    block = lines[index + 2:end]
    # This is the exact upstream Kani 0.69.0 documentation marker.
    labels = [line.strip() for line in block if line.lstrip().startswith("/// Check for ")]
    expected = f'/// Check for `{failure.kind}`: "{failure.description}"'
    if labels != [expected]:
        return None
    code = [line.strip() for line in block if line.strip() and not line.lstrip().startswith("//")]
    signature = rf"fn kani_concrete_playback_{re.escape(identifier)}_[0-9]{{1,20}}\(\) \{{"
    if (
        len(code) < 6 or code[0] != "#[test]" or re.fullmatch(signature, code[1]) is None
        or code[2] != "let concrete_vals: Vec<Vec<u8>> = vec!["
        or code[-3:] != ["];", f"kani::concrete_playback_run(concrete_vals, {identifier});", "}"]
    ):
        return None
    groups = []
    for line in code[3:-3]:
        row = _VECTOR.fullmatch(line)
        if row is None:
            return None
        groups.append([int(value) for value in row.group(1).split(", ")] if row.group(1) else [])
    try:
        return concrete_values(groups)
    except InputError:
        return None
