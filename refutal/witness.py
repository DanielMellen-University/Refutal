"""Portable witnesses retain only the prefix needed to reproduce a failure."""

from dataclasses import asdict
from typing import Any

from .cbmc_witness import replay_cbmc
from .fuzz_replay import replay_fuzz
from .invariants import Invariant
from .jsonio import InputError
from .kani_witness import replay_kani
from .manifest import parse_checks, parse_name
from .runner import Result, evaluate
from .trace import State, parse_states
from .tlc_witness import replay_tlc


def build_witness(result: Result, checks: tuple[Invariant, ...], states: list[State]) -> dict:
    if result.status != "fail" or result.violation is None:
        raise ValueError("only failing cases have witnesses")
    return {
        "version": 1,
        "case": result.name,
        "checks": [check.as_dict() for check in checks],
        "states": states[: result.inspected_steps],
        "violation": asdict(result.violation),
    }


def replay(raw: Any) -> Result:
    if isinstance(raw, dict) and raw.get("kind") == "cbmc":
        return replay_cbmc(raw)
    if isinstance(raw, dict) and raw.get("kind") == "kani":
        return replay_kani(raw)[0]
    if isinstance(raw, dict) and raw.get("kind") == "tlc":
        return replay_tlc(raw)
    if isinstance(raw, dict) and raw.get("kind") == "fuzz":
        return replay_fuzz(raw)
    if not isinstance(raw, dict) or set(raw) != {"version", "case", "checks", "states", "violation"}:
        raise InputError("invalid witness object")
    if type(raw["version"]) is not int or raw["version"] != 1:
        raise InputError("witness version must be 1")
    violation = raw["violation"]
    if (
        not isinstance(violation, dict)
        or set(violation) != {"step", "invariant", "detail"}
        or type(violation["step"]) is not int
        or not isinstance(violation["invariant"], str)
        or not isinstance(violation["detail"], str)
    ):
        raise InputError("invalid witness violation record")
    states = parse_states(raw["states"])
    result = evaluate(parse_name(raw["case"]), parse_checks(raw["checks"]), states)
    if result.violation is None or asdict(result.violation) != violation or result.inspected_steps != len(states):
        raise InputError("witness does not reproduce the recorded first violation at its final step")
    return result
