"""Run a manifest without executing target programs."""

from dataclasses import dataclass
from pathlib import Path

from .jsonio import InputError
from .manifest import read_manifest, resolve_trace
from .runner import Result, evaluate
from .trace import read_states
from .witness import build_witness


@dataclass(frozen=True)
class Run:
    results: list[Result]
    witness: dict | None = None


def run_manifest(path: Path, *, collect_witness: bool = False) -> Run:
    results = []
    witness = None
    for case in read_manifest(path):
        if case.skip is not None:
            results.append(Result(case.name, "skip", reason=case.skip))
            continue
        if case.trace is None:
            results.append(Result(case.name, "unavailable", reason=f"{case.adapter} adapter is not implemented"))
            continue
        try:
            states = read_states(resolve_trace(path, case.trace))
            result = evaluate(case.name, case.checks, states)
            results.append(result)
            if collect_witness and witness is None and result.status == "fail":
                witness = build_witness(result, case.checks, states)
        except InputError as exc:
            results.append(Result(case.name, "error", reason=str(exc)))
    return Run(results, witness)
