"""Dashboard pages over saved runs. Rendering only, no checker execution."""

from .dashboard_html import badge, esc, page
from .dashboard_model import SavedRun
from .evidence import Finding, OUTCOMES
from .explain_findings import from_finding


def _counts(run: SavedRun) -> str:
    counts = run.outcome_counts()
    return ", ".join(f"{counts[outcome]} {outcome}" for outcome in OUTCOMES)


def index_page(runs: tuple[SavedRun, ...]) -> str:
    """List every saved run with its outcome counts."""
    rows = []
    for index, run in enumerate(runs):
        rows.append(
            f'<tr><td><a href="/run/{index}">{esc(run.name)}</a></td>'
            f"<td>{len(run.findings)}</td><td>{esc(_counts(run))}</td></tr>"
        )
    body = (
        "<h1>Saved runs</h1>\n"
        "<p>Results loaded from local files. Nothing here reruns a checker.</p>\n"
        "<table><tr><th>Run</th><th>Checks</th><th>Outcomes</th></tr>"
        + "".join(rows)
        + "</table>"
    )
    return page("Saved runs", body)


def run_page(run_index: int, run: SavedRun, outcome: str | None = None) -> str:
    """List one run's checks grouped by target, optionally filtered."""
    shown = run.filtered(outcome)
    sections = []
    for target, rows in run.by_target():
        visible = [row for row in rows if row in shown]
        if not visible:
            continue
        items = []
        for row in visible:
            position = run.findings.index(row)
            items.append(
                f'<tr><td><a href="/run/{run_index}/check/{position}">{esc(row.check)}</a></td>'
                f"<td>{badge(row.outcome)}</td><td>{esc(row.scope)}</td>"
                f"<td>{row.observed_steps}</td></tr>"
            )
        sections.append(
            f"<h2>{esc(target)}</h2>"
            "<table><tr><th>Check</th><th>Outcome</th><th>Scope</th>"
            "<th>Observed steps</th></tr>" + "".join(items) + "</table>"
        )
    heading = f"<h1>{esc(run.name)}</h1><p>{esc(_counts(run))}</p>"
    return page(run.name, heading + "".join(sections))


def _explanation_steps(row: Finding) -> str:
    explanation = from_finding(row)
    items = "".join(f"<li>{esc(step.sentence)}</li>" for step in explanation.steps)
    return f"<h2>{esc(explanation.heading)}</h2><ol>{items}</ol>"


def check_page(run_index: int, run: SavedRun, position: int) -> str:
    """Show one check, its outcome, and its plain-English explanation."""
    row = run.finding(position)
    body = [f"<h1>{esc(row.check)}</h1>"]
    body.append(f"<p>Target {esc(row.target)}: {badge(row.outcome)} "
                f"({esc(row.scope)}, {row.observed_steps} observed steps)</p>")
    if row.counterexample is not None:
        hit = row.counterexample
        body.append(
            f"<p>Counterexample at step {hit.step}: invariant "
            f"<code>{esc(hit.invariant)}</code>: {esc(hit.detail)}</p>"
        )
    if row.reason:
        body.append(f"<p>{esc(row.reason)}</p>")
    body.append(_explanation_steps(row))
    body.append(f'<p><a href="/run/{run_index}">Back to {esc(run.name)}</a></p>')
    return page(row.check, "".join(body))
