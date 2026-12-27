"""Run configured checks and retain normalized evidence."""

from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import platform
from time import perf_counter_ns

from . import __version__
from .cbmc_run import run_cbmc
from .config import ConfiguredCheck
from .fuzz_run import run_fuzz
from .jsonio import InputError
from .kani_discovery import MAX_HARNESSES
from .kani_run import KaniRecord, run_kani
from .runner import Result, Violation
from .suite import run_case
from .tlc_run import run_tlc
from .tlc_witness import build_tlc_witness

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
    allow_cbmc: bool = False,
    allow_kani: bool = False,
    allow_tlc: bool = False,
    allow_fuzz: bool = False,
) -> tuple[list[Finding], dict | None]:
    if selected:
        unknown = set(selected) - {entry.case.name for entry in checks}
        if unknown:
            raise InputError("unknown configured checks: " + ", ".join(map(ascii, sorted(unknown))))

    active = [entry for entry in checks if not selected or entry.case.name in selected]
    enabled_kani = sum(1 for entry in active if allow_kani and entry.kani is not None and entry.case.skip is None)
    if enabled_kani > 2 or len(active) + enabled_kani * (MAX_HARNESSES - 1) > 256:
        raise InputError("select fewer configured checks: a run allows two Kani models and up to 256 result rows")

    if sum(1 for entry in active if allow_tlc and entry.tla is not None and entry.case.skip is None) > 2:
        raise InputError("select fewer configured checks: a run allows two TLC models")
    findings = []
    witness = None
    for entry in active:
        if entry.kani is not None and entry.case.skip is None:
            items = (
                run_kani(path, entry.case.name, entry.kani, os.environ, collect_witness=collect_witness and witness is None)
                if allow_kani else
                (KaniRecord(Result(entry.case.name, "skip", reason="Kani needs explicit --allow-kani"), 0.0),)
            )
            for item in items:
                result = item.result
                versions = {"refutal": __version__, "python": platform.python_version()}
                if item.program is not None:
                    versions["kani"] = item.program
                findings.append(Finding(
                    result.name, entry.target, _STATUS[result.status], item.duration_ms, versions,
                    "bounded_kani" if item.program is not None else "not_run", result.inspected_steps,
                    result.violation, result.reason,
                ))
                if witness is None and item.witness is not None:
                    witness = item.witness
            continue
        started = perf_counter_ns()
        capture = collect_witness and witness is None
        versions = {"refutal": __version__, "python": platform.python_version()}
        scope = "observed_trace" if entry.case.adapter == "trace" else "not_run"
        scope_note = None
        if entry.cbmc is not None and entry.case.skip is None:
            if not allow_cbmc:
                result, captured = Result(entry.case.name, "skip", reason="CBMC needs explicit --allow-cbmc"), None
            else:
                result, captured, program, scope_note = run_cbmc(
                    path, entry.case.name, entry.cbmc, os.environ, collect_witness=capture,
                )
                if program is not None:
                    scope = "bounded_cbmc"
                    versions["cbmc"] = program
        elif entry.fuzz is not None and entry.case.skip is None:
            if not allow_fuzz:
                result, captured = Result(entry.case.name, "skip", reason="fuzzing needs explicit --allow-fuzz"), None
            else:
                record = run_fuzz(path, entry.case.name, entry.fuzz, os.environ, collect_witness=capture)
                result, captured = record.result, record.witness
                if record.engine is not None:
                    scope = "fuzz_campaign"
                    versions["fuzz"] = record.program or record.engine
                    scope_note = (
                        f"reviewed harness SHA-256 {entry.fuzz.sha256}; seed {entry.fuzz.seed}; "
                        f"time budget {entry.fuzz.time_budget}s"
                    )
        elif entry.tla is not None and entry.case.skip is None:
            if not allow_tlc:
                result, captured = Result(entry.case.name, "skip", reason="TLC needs explicit --allow-tlc"), None
            else:
                record = run_tlc(path, entry.case.name, entry.tla, os.environ)
                result, captured = record.result, None
                if record.program is not None:
                    scope = "bounded_tlc_model"
                    versions["tlc"] = record.program
                    scope_note = (
                        f"reviewed spec SHA-256 {entry.tla.spec_sha256}; config SHA-256 {entry.tla.config_sha256}; "
                        f"TLC jar SHA-256 {record.jar_sha256}; time limit {entry.tla.options.timeout}s"
                    )
                if capture and record.failure is not None:
                    captured = build_tlc_witness(entry.tla, record)
        else:
            result, captured = run_case(path, entry.case, collect_witness=capture)
            if entry.case.adapter == "trace" and result.status not in ("skip", "unavailable"):
                versions["trace"] = "1"
        duration = round((perf_counter_ns() - started) / 1_000_000, 3)
        findings.append(Finding(
            result.name, entry.target, _STATUS[result.status], duration, versions,
            scope,
            result.inspected_steps, result.violation,
            "; ".join(str(x) for x in (result.reason, scope_note) if x is not None) or None,
        ))
        if captured is not None:
            witness = captured
    return findings, witness


def findings_json(findings: list[Finding]) -> str:
    return json.dumps({"version": 1, "results": [asdict(finding) for finding in findings]}, sort_keys=True)


def read_findings(raw: object) -> list[Finding]:
    if not isinstance(raw, dict) or set(raw) != {"version", "results"} or type(raw["version"]) is not int or raw["version"] != 1:
        raise InputError("result document must have version 1 and results")
    rows = raw["results"]
    if not isinstance(rows, list) or len(rows) > 256:
        raise InputError("results must be an array with no more than 256 records")
    fields = set(Finding.__dataclass_fields__)
    findings = []
    for index, row in enumerate(rows):
        if (
            not isinstance(row, dict) or set(row) != fields
            or any(not isinstance(row[k], str) or not row[k] for k in ("check", "target", "scope"))
            or row["outcome"] not in OUTCOMES
            or type(row["duration_ms"]) not in (int, float) or row["duration_ms"] < 0
            or type(row["observed_steps"]) is not int or row["observed_steps"] < 0
            or not isinstance(row["tool_versions"], dict)
            or any(not isinstance(version, str) for version in row["tool_versions"].values())
            or (row["reason"] is not None and not isinstance(row["reason"], str))
        ):
            raise InputError(f"invalid result record {index}")
        counterexample = row["counterexample"]
        if counterexample is not None and (
            not isinstance(counterexample, dict) or set(counterexample) != {"step", "invariant", "detail"}
            or type(counterexample["step"]) is not int or counterexample["step"] < 0
            or counterexample["step"] >= row["observed_steps"]
            or not all(isinstance(counterexample[key], str) for key in ("invariant", "detail"))
        ):
            raise InputError(f"invalid counterexample in result record {index}")
        if (row["outcome"] == "counterexample") != (counterexample is not None):
            raise InputError(f"counterexample and outcome disagree in result record {index}")
        findings.append(Finding(**{**row, "counterexample": None if counterexample is None else Violation(**counterexample)}))
    return findings
