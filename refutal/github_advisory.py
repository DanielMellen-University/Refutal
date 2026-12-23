"""Render only the explicitly enabled, bounded GitHub Actions advice."""

from collections import Counter

from .evidence import Finding, OUTCOMES


MAX_ANNOTATIONS = 10
MAX_ANNOTATION_TEXT = 768


def protect_log_text(text: str, *, json_document: bool = False) -> str:
    """Prevent data from being interpreted as a legacy runner command.

    True commands below use a constant modern warning header. On JSON
    stdout, Unicode spelling leaves the decoded evidence unchanged.
    """
    marker = r"\u0023\u0023[" if json_document else r"\x23\x23["
    return text.replace("##[", marker)


def display_text(value: str, limit: int, *, fence_table: bool = False) -> str:
    """Bound printable ASCII without generating control or table syntax."""
    pieces: list[str] = []
    size = 0
    for char in value:
        forbidden = fence_table and char in "|`<>&"
        if forbidden or not 32 <= ord(char) <= 126:
            part = f"\\x{ord(char):02x}" if ord(char) < 128 else char.encode("unicode_escape").decode("ascii")
        else:
            part = char
        if size + len(part) > limit - 3:
            return "".join(pieces) + "..."
        pieces.append(part)
        size += len(part)
    return "".join(pieces)


def escape_annotation_data(text: str) -> str:
    """GitHub Actions data field escaping; fixed headers have no data fields."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def warning_annotation(message: str) -> str:
    bounded = display_text(protect_log_text(message), MAX_ANNOTATION_TEXT)
    return "::warning title=Refutal advisory::" + escape_annotation_data(bounded)


def local_evidence(item: Finding) -> str:
    """Select concise evidence before constructing any bounded UI strings."""
    hit = item.counterexample
    if hit is not None:
        legend = display_text(hit.invariant, 100)
        detail = display_text(hit.detail, 250)
        return f"step {hit.step}, invariant {legend}: {detail}"
    if item.outcome == "proved" and item.scope == "observed_trace":
        return f"All {item.observed_steps} observed steps satisfied the configured checks."
    return display_text(item.reason or "No additional evidence.", 270)


def finding_annotation(item: Finding) -> str:
    check = display_text(item.check, 120)
    target = display_text(item.target, 140)
    return warning_annotation(f"Counterexample in {check} on {target}: {local_evidence(item)}")


def annotations(findings: list[Finding]) -> tuple[str, ...]:
    failures = [item for item in findings if item.outcome == "counterexample"]
    if len(failures) <= MAX_ANNOTATIONS:
        return tuple(finding_annotation(item) for item in failures)
    shown = MAX_ANNOTATIONS - 1
    return (
        *(finding_annotation(item) for item in failures[:shown]),
        warning_annotation(f"{len(failures) - shown} additional counterexamples; see the full Refutal report."),
    )


def markdown_cell(value: str, *, limit: int = 300) -> str:
    """Literal text in a GFM code span with no inline or table delimiters."""
    text = display_text(value, limit, fence_table=True)
    return "`" + (text or "-") + "`"


def render_summary(findings: list[Finding]) -> str:
    counts = Counter(item.outcome for item in findings)
    lines = [
        "### Refutal advisory report",
        "",
        "Counterexamples are warnings in this mode. Input or operational errors still fail. "
        "A skipped check was not verified.",
        "",
        "| Check | Target | Outcome | Scope | Observed evidence |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in findings:
        # Keep canonical outcome labels separate from warnings and preserve all rows.
        outcome = "counterexample (warning)" if item.outcome == "counterexample" else item.outcome
        cells = (
            markdown_cell(item.check, limit=120),
            markdown_cell(item.target, limit=140),
            markdown_cell(outcome, limit=80),
            markdown_cell(item.scope, limit=80),
            markdown_cell(local_evidence(item)),
        )
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "Summary: " + ", ".join(f"{counts[outcome]} {outcome}" for outcome in OUTCOMES) + "."])
    return "\n".join(lines)
