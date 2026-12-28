"""Read bounded witnesses as evidence, without validating by replay."""

from typing import Any

from .explanation import Explanation, Step, label
from .jsonio import InputError

MAX_EVENTS = 256
KNOWN_KINDS = {"observed", "cbmc", "kani", "fuzz", "tlc"}


def witness_header(raw: object) -> tuple[str, str, dict[str, Any]]:
    if not isinstance(raw, dict) or type(raw.get("version")) is not int or raw["version"] != 1:
        raise InputError("explain requires a version 1 witness")
    kind, name = raw.get("kind", "observed"), raw.get("case")
    if not isinstance(kind, str) or kind not in KNOWN_KINDS:
        raise InputError("unsupported witness kind")
    if not isinstance(name, str) or not 1 <= len(name) <= 512:
        raise InputError("invalid witness case label")
    hit = raw.get("violation")
    if (
        not isinstance(hit, dict) or set(hit) != {"step", "invariant", "detail"}
        or type(hit["step"]) is not int or not 0 <= hit["step"] <= 10_000
        or not isinstance(hit["invariant"], str) or not 1 <= len(hit["invariant"]) <= 512
        or not isinstance(hit["detail"], str)
    ):
        raise InputError("invalid recorded witness violation")
    return kind, name, hit


def event_rows(raw: object) -> list[dict]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_EVENTS:
        raise InputError("explain requires 1 to 256 recorded events")
    if any(not isinstance(row, dict) for row in raw):
        raise InputError("recorded events must be objects")
    return raw


def failed_step(hit: dict[str, Any]) -> Step:
    return Step(f"The check {label(hit['invariant'])} failed at recorded step {hit['step']}.")


def observed(raw: dict, name: str, hit: dict) -> Explanation:
    rows = event_rows(raw.get("states"))
    if hit["step"] != len(rows) - 1:
        raise InputError("recorded failure is not the final observed state")
    steps = [Step(f"The trace recorded state {index} with {len(row)} fields.")
             for index, row in enumerate(rows)]
    return Explanation(f"Observed trace: {label(name)}", (*steps, failed_step(hit)))
