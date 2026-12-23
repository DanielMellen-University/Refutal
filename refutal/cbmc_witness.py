"""Portable replay of captured CBMC input and assertion evidence, not C execution."""

from dataclasses import asdict
import json
from typing import Any

from .cbmc_counterexample import CbmcCounterexample, cbmc_counterexample
from .cbmc_model import CbmcModel, parse_cbmc_model
from .cbmc_output import CbmcProperty
from .cbmc_trace import trace_inputs, trace_text
from .jsonio import InputError
from .manifest import parse_name
from .runner import Result

_KEYS = {"version", "kind", "case", "program", "model", "trace", "inputs", "violation"}


def cbmc_reason(unwind: int) -> str:
    return f"CBMC reported a counterexample at unwind {unwind}"


def build_cbmc_witness(model: CbmcModel, program: str, found: CbmcCounterexample) -> dict:
    return {
        "version": 1,
        "kind": "cbmc",
        "case": found.result.name,
        "program": program,
        "model": {"source": model.source, "sha256": model.sha256, "unwind": model.options.unwind,
                  "timeout": model.options.timeout, "checks": list(model.options.checks)},
        "trace": list(found.steps),
        "inputs": trace_inputs(found.steps),
        "violation": asdict(found.result.violation),
    }


def replay_cbmc(raw: Any) -> Result:
    if (
        not isinstance(raw, dict) or set(raw) != _KEYS
        or type(raw["version"]) is not int or raw["version"] != 1 or raw["kind"] != "cbmc"
    ):
        raise InputError("invalid CBMC witness schema")
    name = parse_name(raw["case"])
    model = parse_cbmc_model(raw["model"])
    trace_text(raw["program"], "program version")
    violation = raw["violation"]
    if not isinstance(violation, dict) or set(violation) != {"step", "invariant", "detail"}:
        raise InputError("invalid CBMC witness violation")
    identifier = trace_text(violation.get("invariant"), "witness property")
    found = cbmc_counterexample(name, model.source, CbmcProperty(
        identifier, "captured CBMC counterexample", "FAILURE", None, raw["trace"],
    ), cbmc_reason(model.options.unwind))
    rebuilt = build_cbmc_witness(model, raw["program"], found)
    if json.dumps(rebuilt, sort_keys=True, allow_nan=False) != json.dumps(raw, sort_keys=True, allow_nan=False):
        raise InputError("CBMC witness does not reproduce its captured inputs and terminal failure")
    return found.result
