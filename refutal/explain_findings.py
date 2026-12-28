"""Project versioned report rows without opening a checker or a target."""

from .evidence import Finding
from .explanation import Explanation, Step, label

_SCOPE = {
    "bounded_cbmc": "CBMC",
    "bounded_kani": "Kani",
    "fuzz_campaign": "Fuzz checker",
    "bounded_tlc_model": "TLC",
    "observed_trace": "Observed trace",
    "not_run": "Configured check",
}


def from_finding(finding: Finding) -> Explanation:
    """Keep only summary evidence actually present in a report row."""
    heading = f"{_SCOPE.get(finding.scope, 'Saved check')}: {label(finding.check)}"
    if finding.counterexample is None:
        outcome = {
            "proved": "The saved result records a pass within the reported scope.",
            "skipped": "The saved result records that the check was skipped.",
            "error": "The saved result records an operational error, not a failed property.",
        }[finding.outcome]
        return Explanation(heading, (Step(outcome),))
    hit = finding.counterexample
    steps = [
        Step(f"The saved result records {finding.observed_steps} observed steps, not their inputs or state changes."),
    ]
    incomplete = "so verification is incomplete"
    if finding.scope == "bounded_cbmc" and finding.reason and incomplete in finding.reason:
        steps.append(Step("The saved result also reports an unwind bound, so verification is incomplete."))
    steps.append(Step(f"The check {label(hit.invariant)} failed at recorded step {hit.step}."))
    return Explanation(heading, tuple(steps))
