"""Exit policy for completed configured reports, not a trust or approval gate."""

from enum import Enum
from typing import Iterable

from .evidence import Finding


class RunMode(Enum):
    NORMAL = "normal"
    STRICT = "strict"
    ADVISORY = "advisory"


def completed_exit(findings: Iterable[Finding], mode: RunMode) -> int:
    """Operational errors stay nonzero whether the checks are advisory or not."""
    outcomes = {finding.outcome for finding in findings}
    if "error" in outcomes:
        return 2
    if mode is RunMode.STRICT and "counterexample" in outcomes:
        return 1
    return 0
