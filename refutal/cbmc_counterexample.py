"""Materialize the observed failing CBMC trace as a Refutal result."""

from dataclasses import asdict, dataclass

from .cbmc_location import ModelLocation, model_location
from .cbmc_output import CbmcProperty
from .cbmc_trace import normalize_trace
from .cbmc_verdict import is_unwind_property
from .jsonio import InputError
from .runner import Result, Violation


@dataclass(frozen=True)
class CbmcCounterexample:
    result: Result
    location: ModelLocation
    steps: tuple[dict, ...]


def cbmc_counterexample(name: str, source: str, prop: CbmcProperty, reason: str) -> CbmcCounterexample:
    if prop.status != "FAILURE" or is_unwind_property(prop.identifier):
        raise InputError("only a failed CBMC model property has a counterexample")
    steps = normalize_trace(prop.trace, source, prop.identifier)
    if any(step["stepType"] == "failure" and is_unwind_property(step["property"]) for step in steps[:-1]):
        raise InputError("CBMC counterexample crosses a failed unwind check; a valid model trace is required")
    failure = steps[-1]
    location = model_location(failure.get("sourceLocation"), source) or prop.location
    if location is None:
        raise InputError("CBMC did not identify a failing line in the reviewed C model")
    # Some CBMC versions put the source location only on the property result.
    failure["sourceLocation"] = asdict(location)
    detail = f"{location.file}:{location.line}: {failure['reason']}"
    result = Result(name, "fail", len(steps), Violation(len(steps) - 1, prop.identifier, detail), reason)
    return CbmcCounterexample(result, location, steps)
