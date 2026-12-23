"""Run configured checks and retain normalized evidence."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import platform
from time import perf_counter_ns

from . import __version__
from .config import ConfiguredCheck
from .jsonio import InputError
from .runner import Violation
from .suite import run_case

OUTCOMES = ("proved", "counterexample", "error", "skipped")
_STATUS = {"pass": "proved", "fail": "counterexample", "error": "error", "skip": "skipped", "unavailable": "skipped"}


@dataclass(frozen=True)
class Finding:
    check: str
    target: str
    outcome: str
    duration_ms: float
    tool_versions: dict[str, str]
    scope: str
    observed_steps: int
    counterexample: Violation | None
    reason: str | None


def run_config(
    path: Path,
    checks: tuple[ConfiguredCheck, ...],
    *,
    selected: list[str] | None = None,
    collect_witness: bool = False,
) -> tuple[list[Finding], dict | None]:
    if selected:
        unknown = set(selected) - {entry.case.name for entry in checks}
        if unknown:
            raise InputError("unknown configured checks: " + ", ".join(map(ascii, sorted(unknown))))

    findings = []
    witness = None
    for entry in checks:
        if selected and entry.case.name not in selected:
            continue
        started = perf_counter_ns()
        result, captured = run_case(path, entry.case, collect_witness=collect_witness and witness is None)
        duration = round((perf_counter_ns() - started) / 1_000_000, 3)
        versions = {"refutal": __version__, "python": platform.python_version()}
        if entry.case.adapter == "trace" and result.status not in ("skip", "unavailable"):
            versions["trace"] = "1"
        findings.append(Finding(
            result.name, entry.target, _STATUS[result.status], duration, versions,
            "observed_trace" if entry.case.adapter == "trace" else "not_run",
            result.inspected_steps, result.violation, result.reason,
        ))
        if captured is not None:
            witness = captured
    return findings, witness


def findings_json(findings: list[Finding]) -> str:
    return json.dumps({"version": 1, "results": [asdict(finding) for finding in findings]}, sort_keys=True)
