"""Classify completed TLC runs using frame codes and the process status."""

from dataclasses import dataclass
import re

from .jsonio import InputError
from .tlc_frames import TlcFrame
from .tlc_states import NAME, TlcState, state_variables
from .tlc_trace import TlcTrace, decode_trace

_FINISHED, _MODE, _SUCCESS, _STATS = 2186, 2187, 2193, 2199
_INITIAL = {2107: ("invariant", "Invariant"), 2108: ("property", "Property")}
_BEHAVIOR = {2110: ("invariant", "Invariant"), 2112: ("property", "Action property")}
_DEADLOCK, _TEMPORAL = 2114, 2116
_CODES = {2107: 12, 2108: 13, 2110: 12, 2112: 13, 2114: 11, 2116: 13}
_ADORNMENTS = {2121, 2264}  # Trace introductions, not independent failures.
_TRACE = {2217, 2218, 2122}
_NUM = r"(?:[0-9]{1,19}|[0-9]{1,3}(?:,[0-9]{3}){1,6})"
_QUEUE = re.compile(rf"({_NUM}) states generated, ({_NUM}) distinct states found, ({_NUM}) states left on queue\.")


@dataclass(frozen=True)
class TlcFailure:
    kind: str
    property: str
    trace: TlcTrace


@dataclass(frozen=True)
class TlcVerdict:
    failure: TlcFailure | None
    explored: int | None = None


def _complete(frames: tuple[TlcFrame, ...]) -> None:
    modes = [i for i, frame in enumerate(frames) if frame.code == _MODE and frame.severity == 0]
    if len(modes) != 1 or frames[-1].code != _FINISHED or frames[-1].severity != 0:
        raise InputError("TLC did not finish a complete model-checking run")
    if sum(item.code == _FINISHED for item in frames) != 1:
        raise InputError("TLC output contains multiple completion messages")


def _success(frames: tuple[TlcFrame, ...], finish: int | None) -> TlcVerdict:
    if finish != 0 or sum(item.code == _SUCCESS and item.severity == 0 for item in frames) != 1:
        raise InputError(f"TLC did not produce a completed verdict (exit {finish})")
    if any(item.severity in (1, 2, 4) or item.code in _TRACE for item in frames):
        raise InputError("TLC completion conflicts with an error or counterexample")
    summaries = [item for item in frames if item.code == _STATS and item.severity == 0]
    match = _QUEUE.fullmatch(summaries[0].body) if len(summaries) == 1 else None
    if match is None:
        raise InputError("TLC completion is missing final state statistics")
    total, distinct, pending = (int(value.replace(",", "")) for value in match.groups())
    if pending or not 0 < distinct <= total:
        raise InputError("TLC completion was empty or the state queue was not exhausted")
    return TlcVerdict(None, distinct)


def _violation(trigger: TlcFrame, rest: tuple[TlcFrame, ...]) -> TlcFailure:
    code = trigger.code
    if code in _INITIAL:
        kind, label = _INITIAL[code]
        sample = re.fullmatch(rf"{label} ({NAME}) is violated by the initial state:\n(.+)", trigger.body, re.S)
        if sample is None or any(item.code in _TRACE for item in rest):
            raise InputError("TLC initial-state violation is malformed or ambiguous")
        trace = TlcTrace((TlcState("<Initial predicate>", state_variables(sample[2])),))
        return TlcFailure(kind, sample[1], trace)
    trace = decode_trace(rest)
    if code in _BEHAVIOR:
        kind, label = _BEHAVIOR[code]
        match = re.fullmatch(rf"{label} ({NAME}) is violated\.", trigger.body)
        if match is None or trace.end is not None:
            raise InputError("TLC safety violation is malformed or carries a temporal loop")
        return TlcFailure(kind, match[1], trace)
    if code == _DEADLOCK:
        if trigger.body != "Deadlock reached." or trace.end is not None:
            raise InputError("malformed TLC deadlock trace")
        return TlcFailure("deadlock", "deadlock", trace)
    match = re.fullmatch(rf"Temporal property ({NAME}) was violated\.", trigger.body)
    if trace.end is None:
        raise InputError("TLC liveness counterexample is missing its loop or stutter ending")
    if match is None and trigger.body != "Temporal properties were violated." and not re.fullmatch(
        r"Temporal properties [A-Za-z0-9_, ]{1,512} were violated\.", trigger.body,
    ):
        raise InputError("malformed TLC temporal violation")
    return TlcFailure("liveness", match[1] if match else "temporal properties", trace)


def classify_tlc(frames: tuple[TlcFrame, ...], finish: int | None) -> TlcVerdict:
    _complete(frames)
    witnesses = [i for i, frame in enumerate(frames) if frame.code in _CODES]
    if not witnesses:
        return _success(frames, finish)
    index = witnesses[0]
    trigger, before, after = frames[index], frames[:index], frames[index + 1:]
    if (
        len(witnesses) != 1 or trigger.severity != 1 or _CODES[trigger.code] != finish
        or any(item.code == _SUCCESS for item in frames)
        or any(item.severity in (1, 2, 4) or item.code in _TRACE for item in before)
        or any(item.severity in (1, 2) and item.code not in _ADORNMENTS for item in after)
    ):
        raise InputError("TLC failure frames and process status disagree")
    return TlcVerdict(_violation(trigger, after))
