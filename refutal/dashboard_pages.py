"""Dashboard pages over saved runs. Rendering only, no checker execution."""

from .dashboard_html import badge, esc, page
from .dashboard_model import SavedRun
from .evidence import OUTCOMES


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
