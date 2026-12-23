"""Normalize ordered CBMC trace events and find the reported assertion."""

from dataclasses import asdict
from typing import Any

from .cbmc_location import model_location
from .cbmc_values import evidence_value
from .jsonio import InputError

MAX_TRACE_STEPS = 256
_KINDS = {"input", "assignment", "failure", "location-only", "loop-head", "function-call", "function-return", "output"}


def trace_text(raw: Any, label: str) -> str:
    if not isinstance(raw, str) or not raw or len(raw) > 512:
        raise InputError(f"invalid CBMC {label}")
    return raw


def normalize_trace(raw: Any, source: str, property_id: str) -> tuple[dict, ...]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_TRACE_STEPS:
        raise InputError(f"CBMC trace requires between 1 and {MAX_TRACE_STEPS} steps")
    steps = []
    for step in raw:
        if not isinstance(step, dict) or not isinstance(step.get("stepType"), str):
            raise InputError("invalid CBMC trace step")
        kind, thread = step["stepType"], step.get("thread", 0)
        if type(thread) is not int or not 0 <= thread <= 65535:
            raise InputError("invalid CBMC trace thread")
        normalized: dict = {"stepType": kind, "thread": thread}
        if kind not in _KINDS:
            raise InputError("unknown CBMC trace step")
        location = model_location(step.get("sourceLocation"), source)
        if location is not None:
            normalized["sourceLocation"] = asdict(location)
        if kind == "input":
            normalized["inputID"] = trace_text(step.get("inputID"), "input ID")
            if not isinstance(step.get("values"), list) or not step["values"]:
                raise InputError("CBMC input step has no values")
            normalized["values"] = evidence_value(step["values"])
        elif kind == "assignment":
            normalized["lhs"] = trace_text(step.get("lhs"), "assignment target")
            if "value" not in step:
                raise InputError("CBMC assignment step has no value")
            normalized["value"] = evidence_value(step["value"])
        elif kind == "failure":
            normalized["property"] = trace_text(step.get("property"), "failure property")
            normalized["reason"] = trace_text(step.get("reason"), "failure reason")
        steps.append(normalized)
        if kind == "failure" and normalized["property"] == property_id:
            return tuple(steps)
    raise InputError("CBMC trace does not contain its reported failure")


def trace_inputs(steps: tuple[dict, ...]) -> list[dict]:
    return [
        {"step": index, "id": row["inputID"], "values": row["values"]}
        for index, row in enumerate(steps) if row["stepType"] == "input"
    ]
