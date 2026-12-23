"""Serialize and replay Kani failure evidence without executing Rust."""

from dataclasses import asdict
import json
from typing import Any

from .cbmc_verdict import is_unwind_property
from .jsonio import InputError
from .kani_concrete import concrete_values
from .kani_model import KaniModel, parse_kani_model
from .kani_options import KANI_VERSION, harness_name
from .kani_output import export_target, object_record
from .kani_playback import render_playback
from .kani_properties import KaniProperty, property_id, property_text
from .manifest import parse_name
from .runner import Result, Violation

_FIELDS = {"version", "kind", "case", "harness", "program", "target", "model", "failure", "bytes", "violation"}


def counterexample(case: str, model: KaniModel, failure: KaniProperty) -> Result:
    if failure.kind in ("unwind", "recursion") or is_unwind_property(failure.identifier):
        raise InputError("a failed unwind check is not an ordinary Kani counterexample")
    location = f"{model.source}:{failure.line}: " if failure.line is not None else ""
    return Result(case, "fail", 1, Violation(0, failure.identifier, location + failure.description),
                  f"Kani reported a counterexample at unwind {model.options.unwind}")


def build_kani_witness(case: str, name: str, model: KaniModel, target: str, failure: KaniProperty,
                       groups: tuple[tuple[int, ...], ...] | None) -> dict:
    if groups is not None and not failure.trace_available:
        raise InputError("Kani concrete replay requires a recorded failed-property trace")
    return {
        "version": 1, "kind": "kani", "case": case, "harness": name, "program": KANI_VERSION, "target": target,
        "model": {"source": model.source, "sha256": model.sha256, "unwind": model.options.unwind,
                  "timeout": model.options.timeout},
        "failure": asdict(failure), "bytes": None if groups is None else [list(group) for group in groups],
        "violation": asdict(counterexample(case, model, failure).violation),
    }


def replay_kani(raw: Any) -> tuple[Result, str | None]:
    record = object_record(raw, "witness")
    if (set(record) != _FIELDS or type(record["version"]) is not int or record["version"] != 1
            or record["kind"] != "kani" or record["program"] != KANI_VERSION):
        raise InputError("invalid or unsupported Kani witness format")
    name = harness_name(record["harness"])
    case = record["case"]
    suffix = "::" + name
    if not isinstance(case, str) or not case.endswith(suffix):
        raise InputError("Kani witness case must identify the recorded harness")
    parse_name(case[:-len(suffix)])
    target = export_target(record["target"])
    model = parse_kani_model(record["model"])
    raw_failure = object_record(record["failure"], "witness failure")
    if set(raw_failure) != {"identifier", "kind", "description", "line", "trace_available"}:
        raise InputError("invalid Kani witness failure")
    if type(raw_failure["trace_available"]) is not bool:
        raise InputError("invalid Kani witness failure")
    line = raw_failure["line"]
    if line is not None and (type(line) is not int or not 1 <= line <= 1_000_000):
        raise InputError("invalid Kani witness failure line")
    failure = KaniProperty(property_id(raw_failure["identifier"]), property_id(raw_failure["kind"]),
                           property_text(raw_failure["description"]), line, raw_failure["trace_available"])
    groups = concrete_values(record["bytes"])
    rebuilt = build_kani_witness(case, name, model, target, failure, groups)
    if json.dumps(rebuilt, sort_keys=True, allow_nan=False) != json.dumps(record, sort_keys=True, allow_nan=False):
        raise InputError("Kani witness does not reproduce its recorded check")
    return counterexample(case, model, failure), None if groups is None else render_playback(name, groups)
