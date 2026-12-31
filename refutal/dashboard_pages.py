"""Dashboard pages over saved runs. Rendering only, no checker execution."""

from .dashboard_html import badge, esc, page
from .dashboard_model import SavedRun
from .evidence import Finding, OUTCOMES
from .explain_findings import from_finding
from .report import explain_command as _explain_command, safe_command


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
    listing = (
        "<table><tr><th scope=\"col\">Run</th><th scope=\"col\">Checks</th>"
        "<th scope=\"col\">Outcomes</th></tr>"
        + "".join(rows)
        + "</table>"
    ) if rows else "<p>No saved runs loaded.</p>"
    body = (
        "<h1>Saved runs</h1>\n"
        "<p>Results loaded from local files. Nothing here reruns a checker.</p>\n"
        + listing
    )
    return page("Saved runs", body)


def run_page(run_index: int, run: SavedRun, outcome: str | None = None) -> str:
    """List one run's checks grouped by target, optionally filtered."""
    shown = run.filtered(outcome)
    sections = []
    for target, rows in run.by_target():
        visible = [
            (position, row)
            for position, row in enumerate(run.findings)
            if row.target == target and row in shown
        ]
        if not visible:
            continue
        items = []
        for position, row in visible:
            items.append(
                f'<tr><td><a href="/run/{run_index}/check/{position}">{esc(row.check)}</a></td>'
                f"<td>{badge(row.outcome)}</td><td>{esc(row.scope)}</td>"
                f"<td>{row.observed_steps}</td></tr>"
            )
        sections.append(
            f"<h2>{esc(target)}</h2>"
            "<table><tr><th scope=\"col\">Check</th><th scope=\"col\">Outcome</th>"
            "<th scope=\"col\">Scope</th><th scope=\"col\">Observed steps</th></tr>" + "".join(items) + "</table>"
        )
    filters = " ".join(
        f'<a href="/run/{run_index}?outcome={name}">{name}</a>' for name in OUTCOMES
    )
    heading = (
        f"<h1>{esc(run.name)}</h1><p>{esc(_counts(run))}</p>"
        f'<p>Show: <a href="/run/{run_index}">all</a> {filters}</p>'
    )
    if outcome is not None:
        heading += f"<p>Showing {esc(outcome)} checks only.</p>"
    if not sections:
        heading += "<p>No checks match.</p>"
    return page(run.name, heading + "".join(sections))


def _explanation_steps(row: Finding) -> str:
    explanation = from_finding(row)
    items = "".join(f"<li>{esc(step.sentence)}</li>" for step in explanation.steps)
    return f"<h2>{esc(explanation.heading)}</h2><ol>{items}</ol>"


def _witness_steps(run: SavedRun, position: int) -> str | None:
    witness = run.witness_for(position)
    if witness is None:
        return None
    items = "".join(
        f"<li>{esc(step.sentence)}</li>" for step in witness.explanation.steps
    )
    return (
        f"<h2>Saved witness steps: {esc(witness.name)}</h2><ol>{items}</ol>"
        "<p>Steps are read from the saved witness file. "
        "No checker or target was executed.</p>"
    )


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
    witness_steps = _witness_steps(run, position)
    body.append(witness_steps if witness_steps is not None else _explanation_steps(row))
    if row.counterexample is not None:
        body.append(
            f'<p><a class="button" href="/run/{run_index}/check/{position}/replay">'
            "Replay counterexample</a></p>"
        )
    body.append(f"<p>Explain in a terminal: <code>{esc(explain_command(run, row))}</code></p>")
    body.append(f'<p><a href="/run/{run_index}">Back to {esc(run.name)}</a></p>')
    return page(row.check, "".join(body))


def explain_command(run: SavedRun, row: Finding) -> str:
    """Terminal command that prints the same explanation offline."""
    # Name only: dashboard pages do not disclose local absolute paths.
    return _explain_command(run.name, row.check)


def replay_page(run_index: int, run: SavedRun, position: int) -> str:
    """Replay a counterexample from saved evidence, step by step.

    When a saved witness was associated with this check at load time,
    its recorded steps are shown from the offline explain projectors.
    No checker or target is executed.
    """
    row = run.finding(position)
    body = [f"<h1>Replay: {esc(row.check)}</h1>"]
    if row.counterexample is None:
        body.append("<p>This check has no counterexample to replay.</p>")
    else:
        hit = row.counterexample
        body.append(
            f"<p>Recorded failure at step {hit.step} of {row.observed_steps} "
            f"observed steps: invariant <code>{esc(hit.invariant)}</code>: "
            f"{esc(hit.detail)}</p>"
        )
        witness = run.witness_for(position)
        witness_steps = _witness_steps(run, position)
        if witness is not None and witness_steps is not None:
            body.append(witness_steps)
            command = safe_command(["refutal", "replay", witness.name])
            body.append(
                f"<p>Replay this saved witness in a terminal: "
                f"<code>{esc(command)}</code></p>"
            )
        else:
            body.append(_explanation_steps(row))
            body.append(
                "<p>No saved witness is associated with this check. Pass the "
                "witness file saved with these results to serve, for example "
                "<code>refutal serve results.json witness.json</code>, to see "
                "its recorded steps here.</p>"
            )
    body.append(f'<p><a href="/run/{run_index}/check/{position}">Back to the check</a></p>')
    return page(f"Replay {row.check}", "".join(body))
