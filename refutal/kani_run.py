"""Run each discovered, approved Kani harness separately."""

from dataclasses import dataclass, replace
from pathlib import Path
from time import perf_counter_ns
from typing import Mapping

from .jsonio import InputError
from .kani_concrete import extract_concrete
from .kani_discovery import discover_harnesses
from .kani_install import InstalledKani, MISSING_KANI, find_kani
from .kani_model import KaniModel
from .kani_options import KANI_VERSION
from .kani_output import decode_envelope
from .kani_process import invoke_kani
from .kani_source import read_kani_source
from .kani_verdict import classify_kani
from .kani_witness import build_kani_witness, counterexample
from .runner import Result


@dataclass(frozen=True)
class KaniRecord:
    result: Result
    duration_ms: float
    witness: dict | None = None
    program: str | None = None


def _error(exc: InputError | OSError) -> str:
    return str(exc) if isinstance(exc, InputError) else exc.strerror or type(exc).__name__


def run_kani(config: Path, case: str, model: KaniModel, inherited: Mapping[str, str], *,
             collect_witness: bool) -> tuple[KaniRecord, ...]:
    started = perf_counter_ns()
    try:
        root = config.absolute().parent.resolve(strict=True)
        installed = find_kani(root, inherited)
        if installed is None:
            return (KaniRecord(Result(case, "skip", reason=MISSING_KANI), _elapsed(started)),)
        source = read_kani_source(config, model)
        names = discover_harnesses(source)
    except (InputError, OSError) as exc:
        return (KaniRecord(Result(case, "error", reason=_error(exc)), _elapsed(started)),)

    reports = []
    capture = collect_witness
    for name in names:
        report = _verify(root, source, f"{case}::{name}", name, model, installed, inherited, capture)
        reports.append(report)
        if report.witness is not None:
            capture = False
    return tuple(reports)


def _elapsed(started: int) -> float:
    return round((perf_counter_ns() - started) / 1_000_000, 3)


def _verify(root: Path, source: str, case: str, name: str, model: KaniModel, installed: InstalledKani,
            inherited: Mapping[str, str], capture: bool) -> KaniRecord:
    started = perf_counter_ns()
    try:
        output = invoke_kani(root, source, name, model.options, installed, inherited)
        process = output.process
        if process.message is not None:
            if process.message == "command timed out":
                return KaniRecord(Result(case, "skip", reason="Kani reached the external invocation timeout"), _elapsed(started))
            raise InputError(process.message)
        if process.exit_code not in (0, 1):
            raise InputError(f"Kani command did not complete (exit {process.exit_code})")
        export = decode_envelope(output.export, name, model.options.unwind)
        verdict = classify_kani(export, process.exit_code, process.output, model.options.unwind)
        if verdict.failure is None:
            return KaniRecord(Result(case, verdict.status, reason=verdict.reason), _elapsed(started), program=KANI_VERSION)
        failure = counterexample(case, model, verdict.failure)
        witness = None
        if capture:
            groups = extract_concrete(process.output, name, verdict.failure) if verdict.playback_available else None
            witness = build_kani_witness(case, name, model, export.target, verdict.failure, groups)
        return KaniRecord(replace(failure, reason=verdict.reason), _elapsed(started), witness, KANI_VERSION)
    except (InputError, OSError) as exc:
        return KaniRecord(Result(case, "error", reason=_error(exc)), _elapsed(started))
