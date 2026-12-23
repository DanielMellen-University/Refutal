"""Normalize TLC state displays as opaque TLA+ value text."""

from dataclasses import dataclass
import re

from .jsonio import InputError
from .tlc_frames import TlcFrame

MAX_STATES = 256
MAX_VARIABLES = 64
MAX_VALUE_BYTES = 4096
MAX_ACTION_BYTES = 512
NAME = r"[A-Za-z_][A-Za-z0-9_]{0,79}"
_NAME = re.compile(NAME, re.ASCII)
_FIELD = re.compile(rf"(?:(/\\) )?({NAME}) = ?(.*)")
_STATE = re.compile(r"([1-9][0-9]{0,2}): (.+)")


@dataclass(frozen=True)
class TlcState:
    action: str
    variables: dict[str, str]


def _utf8_size(value: str) -> int:
    try:
        return len(value.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise InputError("invalid Unicode in TLC trace data") from exc


def value_text(value: object) -> str:
    if (
        not isinstance(value, str) or not value.strip() or _utf8_size(value) > MAX_VALUE_BYTES
        or any(ord(char) < 32 and char not in "\n\t" or ord(char) == 127 for char in value)
    ):
        raise InputError("malformed or oversized TLC variable value")
    return value


def variable_name(name: object) -> str:
    if not isinstance(name, str) or _NAME.fullmatch(name) is None:
        raise InputError("malformed TLC variable name")
    return name


def action_text(value: object) -> str:
    if (
        not isinstance(value, str) or not value or _utf8_size(value) > MAX_ACTION_BYTES
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise InputError("malformed or oversized TLC state action")
    return value


def state_variables(body: str) -> dict[str, str]:
    fields: dict[str, list[str]] = {}
    key, conjuncts = None, False
    for line in body.split("\n"):
        match = _FIELD.fullmatch(line)
        if match is None:
            if key is None or (line and not line.startswith((" ", "\t"))):
                raise InputError("could not read a TLC state assignment")
            fields[key].append(line)
            continue
        conjunct, key, value = match.groups()
        if key in fields or len(fields) >= MAX_VARIABLES or (fields and not (conjuncts and conjunct)):
            raise InputError("TLC state contains duplicate, excess or malformed assignments")
        conjuncts = bool(conjunct)
        fields[key] = [value]
    if not fields:
        raise InputError("TLC state contains no assignments")
    return {name: value_text("\n".join(lines).strip()) for name, lines in sorted(fields.items())}


def displayed_state(frame: TlcFrame, index: int) -> TlcState:
    heading, _, body = frame.body.partition("\n")
    match = _STATE.fullmatch(heading)
    if frame.code != 2217 or frame.severity != 4 or match is None or int(match[1]) != index:
        raise InputError("TLC state numbers must form one contiguous sequence")
    return TlcState(action_text(match[2]), state_variables(body))
