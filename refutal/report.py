"""Human-readable and versioned JSON reports."""

import shlex

from collections import Counter
import json

from .evidence import Finding, OUTCOMES
from .runner import Result

_VERDICTS = {"pass": "PASS", "fail": "FAIL", "skip": "SKIP", "unavailable": "UNAVAILABLE", "error": "ERROR"}


def render_text(results: list[Result]) -> str:
    lines = []
    for result in results:
        summary = f"{_VERDICTS[result.status]} {ascii(result.name)}"
        if result.violation is not None:
            hit = result.violation
            summary += f": step {hit.step}, invariant {ascii(hit.invariant)}: {_one_line(hit.detail)}"
        elif result.status == "pass":
            summary += f": {result.inspected_steps} observed steps"
        elif result.reason:
            summary += f": {ascii(result.reason)}"
        lines.append(summary)
    counts = Counter(result.status for result in results)
    lines.append("Summary: " + ", ".join(f"{counts[status]} {status}" for status in _VERDICTS))
    return "\n".join(lines)


def render_json(results: list[Result]) -> str:
    return json.dumps({"version": 1, "results": [result.as_dict() for result in results]}, sort_keys=True)


def _one_line(value: str) -> str:
    return value.encode("unicode_escape").decode("ascii")


def safe_command(parts: list[str]) -> str:
    """Quote a command for display, or omit it when quoting is unfaithful.

    A control character in an argument cannot be shown both safely and
    faithfully in a copyable snippet: escaping it after quoting changes
    the argument a shell would parse back. Omit the snippet instead.
    """
    if any(char < " " or "\x7f" <= char <= "\x9f"
           for part in parts for char in part):
        return "(command omitted: a name contains control characters)"
    return shlex.join(parts)


def explain_command(source: str, check: str) -> str:
    """Read-only terminal command that prints one saved explanation."""
    return safe_command(["refutal", "explain", source, "--check", check, "--stdout-only"])


def explain_finding(finding: Finding) -> str:
    prefix = f"{ascii(finding.check)} on {ascii(finding.target)}"
    if finding.counterexample is not None:
        hit = finding.counterexample
        detail = f"{prefix}: step {hit.step}, {ascii(hit.invariant)}: {_one_line(hit.detail)}"
        if finding.scope in ("bounded_cbmc", "bounded_kani") and finding.reason:
            detail += f" ({_one_line(finding.reason)})"
        return detail
    if finding.outcome == "proved":
        if finding.scope in ("bounded_cbmc", "bounded_kani"):
            tool = "Kani" if finding.scope == "bounded_kani" else "CBMC"
            reason = finding.reason or f"{tool} verified the configured properties within its model bounds"
            return f"{prefix}: {_one_line(reason)}"
        return f"{prefix}: all {finding.observed_steps} observed steps satisfied the configured checks"
    return f"{prefix}: {finding.outcome}" + (f" ({_one_line(finding.reason)})" if finding.reason else "")


def advisory_warning(finding: Finding) -> str:
    """Keep the real finding in the concise observed-evidence wording."""
    return "WARNING COUNTEREXAMPLE " + explain_finding(finding)


def summarize_findings(findings: list[Finding], *, advisory: bool = False,
                       source: str | None = None) -> str:
    lines = ["Advisory report: counterexamples warn; operational errors still fail."] if advisory else []
    targets = sorted({finding.target for finding in findings})
    for target in targets:
        rows = [finding for finding in findings if finding.target == target]
        target_counts = Counter(finding.outcome for finding in rows)
        summary = ", ".join(f"{target_counts[outcome]} {outcome}" for outcome in OUTCOMES)
        lines.append(f"{ascii(target)} ({summary})")
        for finding in findings:
            if finding.target == target:
                label = advisory_warning(finding) if advisory and finding.outcome == "counterexample" else (
                    f"{finding.outcome.upper()} {explain_finding(finding)}"
                )
                lines.append(f"  {label}")
                if source is not None:
                    command = explain_command(source, finding.check)
                    lines.append(f"    explain: {command}")
    counts = Counter(finding.outcome for finding in findings)
    lines.append("Summary: " + ", ".join(f"{counts[outcome]} {outcome}" for outcome in OUTCOMES))
    return "\n".join(lines)
