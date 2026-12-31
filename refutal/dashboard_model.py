"""Saved-result runs for the local dashboard, loaded offline."""

from dataclasses import dataclass
from pathlib import Path

from .evidence import OUTCOMES, Finding, read_findings
from .explain_result import witness_explanation
from .explain_witness import witness_header
from .explanation import Explanation
from .jsonio import InputError, load_json

_WITNESS_SCOPES = {
    "observed": "observed_trace",
    "cbmc": "bounded_cbmc",
    "kani": "bounded_kani",
    "fuzz": "fuzz_campaign",
    "tlc": "bounded_tlc_model",
}


@dataclass(frozen=True)
class SavedWitness:
    """A saved witness matched to exactly one counterexample finding."""

    position: int
    source: Path
    explanation: Explanation

    @property
    def name(self) -> str:
        return self.source.name


@dataclass(frozen=True)
class SavedRun:
    """One saved results document, as written by ``refutal run --output``."""

    source: Path
    findings: tuple[Finding, ...]
    witnesses: tuple[SavedWitness, ...] = ()

    @property
    def name(self) -> str:
        return self.source.name

    def outcome_counts(self) -> dict[str, int]:
        """Count every outcome, including zeroes, in report order."""
        return {outcome: sum(row.outcome == outcome for row in self.findings) for outcome in OUTCOMES}

    def by_target(self) -> tuple[tuple[str, tuple[Finding, ...]], ...]:
        """Group checks by target, targets sorted, checks in saved order."""
        targets = sorted({row.target for row in self.findings})
        return tuple(
            (target, tuple(row for row in self.findings if row.target == target))
            for target in targets
        )

    def filtered(self, outcome: str | None) -> tuple[Finding, ...]:
        """Return checks with one outcome, or all checks when unfiltered."""
        if outcome is None:
            return self.findings
        if outcome not in OUTCOMES:
            raise InputError(f"unknown outcome filter: {outcome}")
        return tuple(row for row in self.findings if row.outcome == outcome)

    def witness_for(self, index: int) -> SavedWitness | None:
        """Return the saved witness associated with one check, if any."""
        for witness in self.witnesses:
            if witness.position == index:
                return witness
        return None

    def finding(self, index: int) -> Finding:
        """Return a check by its saved position, for stable dashboard links."""
        if not 0 <= index < len(self.findings):
            raise InputError("no such check in this saved run")
        return self.findings[index]


def load_run(path: Path) -> SavedRun:
    """Load and validate one saved results document without running checks."""
    return SavedRun(Path(path), tuple(read_findings(load_json(Path(path)))))


def load_runs(paths: list[Path]) -> tuple[SavedRun, ...]:
    """Load saved runs, attaching any saved witness files given alongside.

    A witness is associated only when its case, scope, and recorded
    violation exactly match a single counterexample finding across all
    the runs. Unmatched, ambiguous, or duplicate witnesses are refused,
    so a dashboard page can never show another failure's steps. Nothing
    is executed: witness steps come from the offline explain projectors.
    """
    if not paths:
        raise InputError("serve needs at least one saved results file")
    runs: list[SavedRun] = []
    pending: list[tuple[Path, object]] = []
    for path in paths:
        document = load_json(Path(path))
        if isinstance(document, dict) and "case" in document:
            pending.append((Path(path), document))
        else:
            runs.append(SavedRun(Path(path), tuple(read_findings(document))))
    if not runs:
        raise InputError("serve needs at least one saved results file")
    for source, document in pending:
        kind, name, hit = witness_header(document)
        matches = [
            (run_index, position)
            for run_index, run in enumerate(runs)
            for position, row in enumerate(run.findings)
            if row.check == name
            and row.scope == _WITNESS_SCOPES[kind]
            and row.counterexample is not None
            and row.counterexample.step == hit["step"]
            and row.counterexample.invariant == hit["invariant"]
            and row.counterexample.detail == hit["detail"]
        ]
        if len(matches) != 1:
            raise InputError(
                f"saved witness {source.name} does not match exactly one "
                "counterexample in the saved results"
            )
        run_index, position = matches[0]
        run = runs[run_index]
        if run.witness_for(position) is not None:
            raise InputError(f"duplicate saved witness for check {name}")
        witness = SavedWitness(position, source, witness_explanation(document))
        runs[run_index] = SavedRun(
            run.source, run.findings, (*run.witnesses, witness)
        )
    return tuple(runs)
