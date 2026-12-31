"""Saved-result runs for the local dashboard, loaded offline."""

from dataclasses import dataclass
from pathlib import Path

from .evidence import OUTCOMES, Finding, read_findings
from .jsonio import InputError, load_json


@dataclass(frozen=True)
class SavedRun:
    """One saved results document, as written by ``refutal run --output``."""

    source: Path
    findings: tuple[Finding, ...]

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


def load_run(path: Path) -> SavedRun:
    """Load and validate one saved results document without running checks."""
    return SavedRun(Path(path), tuple(read_findings(load_json(Path(path)))))


def load_runs(paths: list[Path]) -> tuple[SavedRun, ...]:
    """Load every saved run the dashboard will list, in the order given."""
    if not paths:
        raise InputError("serve needs at least one saved results file")
    return tuple(load_run(path) for path in paths)
