"""Run a manifest without executing target programs."""

from dataclasses import dataclass
from pathlib import Path

from .jsonio import InputError
from .manifest import Case, read_manifest, resolve_trace
from .runner import Result, evaluate
from .trace import read_states
from .witness import build_witness


@dataclass(frozen=True)
class Run:
    results: list[Result]
    witness: dict | None = None


def run_case(path: Path, case: Case, *, collect_witness: bool = False) -> tuple[Result, dict | None]:
    if case.skip is not None:
        return Result(case.name, "skip", reason=case.skip), None
    if case.trace is None:
        return Result(case.name, "unavailable", reason=f"{case.adapter} adapter is not implemented"), None
    try:
        states = read_states(resolve_trace(path, case.trace))
        result = evaluate(case.name, case.checks, states)
    except InputError as exc:
        return Result(case.name, "error", reason=str(exc)), None
    witness = build_witness(result, case.checks, states) if collect_witness and result.status == "fail" else None
    return result, witness


def run_manifest(path: Path, *, collect_witness: bool = False) -> Run:
    results = []
    witness = None
    for case in read_manifest(path):
        result, captured = run_case(path, case, collect_witness=collect_witness and witness is None)
        results.append(result)
        if captured is not None:
            witness = captured
    return Run(results, witness)
