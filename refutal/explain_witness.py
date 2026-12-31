"""Read bounded witnesses as evidence, without validating by replay."""

from typing import Any

from .explanation import Explanation, Location, Step, label, location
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


def failed_step(hit: dict[str, Any], where: Location | None = None) -> Step:
    return Step(f"The check {label(hit['invariant'])} failed at recorded step {hit['step']}.", where)


def _quantity(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


MAX_OBSERVED_STATES = 10_000
_PREVIEW_STATES = 256


def observed(raw: dict, name: str, hit: dict) -> Explanation:
    rows = raw.get("states")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_OBSERVED_STATES:
        raise InputError(f"explain requires 1 to {MAX_OBSERVED_STATES} recorded states")
    if any(not isinstance(row, dict) for row in rows):
        raise InputError("recorded states must be objects")
    if hit["step"] != len(rows) - 1:
        raise InputError("recorded failure is not the final observed state")
    # Long traces stay viewable: preview the first and last states and
    # name the omitted middle instead of refusing the whole witness.
    if len(rows) <= _PREVIEW_STATES:
        shown = list(enumerate(rows))
        omitted = 0
    else:
        head = _PREVIEW_STATES // 2
        tail = _PREVIEW_STATES - head
        shown = [*enumerate(rows[:head]),
                 *enumerate(rows[-tail:], start=len(rows) - tail)]
        omitted = len(rows) - _PREVIEW_STATES
    steps = []
    for index, row in shown:
        if omitted and index == len(rows) - tail:
            steps.append(Step(f"{omitted} recorded states in between are omitted "
                              "from this preview."))
        steps.append(Step(f"The trace recorded state {index} "
                          f"with {_quantity(len(row), 'field')}."))
    return Explanation(f"Observed trace: {label(name)}", (*steps, failed_step(hit)))


def _cbmc_location(row: dict) -> Location | None:
    source = row.get("sourceLocation")
    return location(source.get("file"), source.get("line")) if isinstance(source, dict) else None


def _cbmc_step(row: dict, index: int) -> Step:
    description = {
        "input": "an input",
        "assignment": "an assignment",
        "failure": "a failure",
        "location-only": "a source location",
        "loop-head": "a loop entry",
        "function-call": "a function call",
        "function-return": "a function return",
        "output": "an output",
    }
    kind = row.get("stepType")
    if not isinstance(kind, str) or kind not in description:
        raise InputError("unsupported CBMC event kind")
    sentence = f"CBMC recorded {description[kind]} at step {index}."
    if kind == "input":
        values = row.get("values")
        if not isinstance(values, list) or not 1 <= len(values) <= MAX_EVENTS:
            raise InputError("CBMC input event has invalid value count")
        sentence += f" The input contains {_quantity(len(values), 'value')}; contents are omitted."
    elif kind == "assignment":
        if "value" not in row:
            raise InputError("CBMC assignment event is missing its value")
        sentence += " The assigned value is omitted."
    return Step(sentence, _cbmc_location(row))


def cbmc(raw: dict, name: str, hit: dict) -> Explanation:
    rows = event_rows(raw.get("trace"))
    if (
        hit["step"] != len(rows) - 1
        or rows[-1].get("stepType") != "failure"
        or rows[-1].get("property") != hit["invariant"]
    ):
        raise InputError("CBMC failure does not agree with its terminal event")
    steps = [_cbmc_step(row, index) for index, row in enumerate(rows[:-1])]
    return Explanation(f"CBMC: {label(name)}", (*steps, failed_step(hit, _cbmc_location(rows[-1]))))


def kani(raw: dict, name: str, hit: dict) -> Explanation:
    failure, model = raw.get("failure"), raw.get("model")
    if (
        not isinstance(failure, dict) or not isinstance(model, dict)
        or failure.get("identifier") != hit["invariant"] or hit["step"] != 0
        or type(failure.get("trace_available")) is not bool
    ):
        raise InputError("Kani failure does not agree with its saved evidence")
    where = location(model.get("source"), failure.get("line"))
    trace = (
        "The witness reports trace availability but contains no ordered state changes."
        if failure["trace_available"] else
        "The witness contains no recorded trace."
    )
    steps = [Step(trace)]
    groups = raw.get("bytes")
    if groups is not None:
        if not failure["trace_available"] or not isinstance(groups, list) or len(groups) > MAX_EVENTS:
            raise InputError("Kani concrete input metadata does not agree with the saved trace")
        steps.append(Step(f"The witness contains {_quantity(len(groups), 'input group')}; contents are omitted."))
    steps.append(failed_step(hit, where))
    return Explanation(f"Kani: {label(name)}", tuple(steps))


def fuzz(raw: dict, name: str, hit: dict) -> Explanation:
    if hit["step"] != 0 or hit["invariant"] != "crash" or not isinstance(raw.get("input_b64"), str):
        raise InputError("invalid recorded fuzz failure metadata")
    return Explanation(f"Fuzz checker: {label(name)}", (
        Step("The saved result records a failing input; its contents and replay details are omitted."),
        Step("It does not record the intervening state changes or establish the cause."),
        failed_step(hit),
    ))


def tlc(raw: dict, name: str, hit: dict) -> Explanation:
    rows = event_rows(raw.get("states"))
    if hit["step"] != len(rows) - 1:
        raise InputError("TLC failure does not identify the last recorded state")
    steps = []
    for index, row in enumerate(rows):
        changed = row.get("changed")
        if (
            type(row.get("index")) is not int or row["index"] != index
            or not isinstance(changed, dict) or len(changed) > MAX_EVENTS
            or (index == 0 and not changed)
        ):
            raise InputError("TLC state delta is malformed or out of order")
        if index == 0:
            sentence = f"TLC recorded the initial state with {_quantity(len(changed), 'variable')}."
        else:
            sentence = f"TLC recorded {_quantity(len(changed), 'variable change')} at state {index}."
        steps.append(Step(sentence))
    ending = _tlc_ending(raw, len(rows))
    if ending is not None:
        steps.append(ending)
    if raw.get("classification") == "liveness" and hit["invariant"] == "temporal properties":
        terminal = Step(f"TLC recorded a temporal-properties failure at step {hit['step']}.")
    else:
        terminal = failed_step(hit)
    return Explanation(f"TLC: {label(name)}", (*steps, terminal))


def _tlc_ending(raw: dict, size: int) -> Step | None:
    classification = raw.get("classification")
    if classification not in ("invariant", "property", "deadlock", "liveness"):
        raise InputError("invalid TLC counterexample classification")
    terminal = raw.get("terminal")
    if classification != "liveness":
        if terminal is not None:
            raise InputError("only TLC liveness evidence can record a terminal loop")
        return Step("TLC recorded a deadlock.") if classification == "deadlock" else None
    if (
        not isinstance(terminal, dict) or set(terminal) != {"kind", "index"}
        or terminal["kind"] not in ("loop", "stutter")
        or type(terminal["index"]) is not int or not 0 <= terminal["index"] < size
        or (terminal["kind"] == "stutter" and terminal["index"] != size - 1)
    ):
        raise InputError("invalid TLC terminal state reference")
    index = terminal["index"]
    if terminal["kind"] == "loop":
        return Step(f"TLC recorded a return to state {index}.")
    return Step(f"TLC recorded state {index} repeating without change.")
