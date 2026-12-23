"""Represent TLC traces with stable changed-variable rows and terminal metadata."""

from dataclasses import dataclass
import re

from .jsonio import InputError
from .tlc_frames import TlcFrame
from .tlc_states import MAX_STATES, TlcState, displayed_state

_BACK = re.compile(r"([1-9][0-9]{0,2}): Back to state(?:: [^\r\n]+)?")
_STUTTER = re.compile(r"([1-9][0-9]{0,2}): Stuttering")
_TRACE_CODES = {2217, 2218, 2122}


@dataclass(frozen=True)
class TraceEnd:
    kind: str
    index: int


@dataclass(frozen=True)
class TlcTrace:
    states: tuple[TlcState, ...]
    end: TraceEnd | None = None

    def deltas(self) -> list[dict]:
        previous: dict[str, str] = {}
        rows = []
        for index, state in enumerate(self.states):
            changed = {name: value for name, value in sorted(state.variables.items()) if previous.get(name) != value}
            rows.append({"index": index, "action": state.action, "changed": changed})
            previous = state.variables
        return rows


def decode_trace(frames: tuple[TlcFrame, ...]) -> TlcTrace:
    states: list[TlcState] = []
    end = None
    for frame in frames:
        if frame.code not in _TRACE_CODES:
            continue
        if end is not None:
            raise InputError("TLC emitted trace data after its terminal marker")
        if frame.code == 2217:
            if len(states) >= MAX_STATES:
                raise InputError("TLC trace exceeds the state limit")
            state = displayed_state(frame, len(states) + 1)
            if states and state.variables.keys() != states[0].variables.keys():
                raise InputError("TLC trace did not report a consistent full set of variables")
            states.append(state)
        else:
            back = frame.code == 2122
            marker = (_BACK if back else _STUTTER).fullmatch(frame.body)
            if frame.severity != 4 or marker is None or not states:
                raise InputError("malformed TLC trace terminal marker")
            number = int(marker[1])
            if back and 1 <= number <= len(states):
                end = TraceEnd("loop", number - 1)
            elif not back and number == len(states) + 1:
                end = TraceEnd("stutter", len(states) - 1)
            else:
                raise InputError("TLC terminal marker does not refer to its trace")
    if not states:
        raise InputError("TLC did not emit a counterexample state")
    return TlcTrace(tuple(states), end)
