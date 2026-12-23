"""Human-readable and versioned JSON reports."""

from collections import Counter
import json

from .runner import Result

_VERDICTS = {"pass": "PASS", "fail": "FAIL", "skip": "SKIP", "unavailable": "UNAVAILABLE", "error": "ERROR"}


def render_text(results: list[Result]) -> str:
    lines = []
    for result in results:
        summary = f"{_VERDICTS[result.status]} {ascii(result.name)}"
        if result.violation is not None:
            hit = result.violation
            summary += f": step {hit.step}, invariant {ascii(hit.invariant)}: {hit.detail}"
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
