"""Run a manifest without executing target programs."""

from pathlib import Path

from .jsonio import InputError
from .manifest import read_manifest, resolve_trace
from .runner import Result, evaluate
from .trace import read_states


def run_manifest(path: Path) -> list[Result]:
    results = []
    for case in read_manifest(path):
        if case.skip is not None:
            results.append(Result(case.name, "skip", reason=case.skip))
            continue
        if case.trace is None:
            results.append(Result(case.name, "unavailable", reason=f"{case.adapter} adapter is not implemented"))
            continue
        try:
            states = read_states(resolve_trace(path, case.trace))
            results.append(evaluate(case.name, case.checks, states))
        except InputError as exc:
            results.append(Result(case.name, "error", reason=str(exc)))
    return results
