"""Dashboard URL routing over saved runs."""

from urllib.parse import parse_qs, urlsplit

from .dashboard_html import esc, page
from .dashboard_model import SavedRun
from .dashboard_pages import check_page, index_page, replay_page, run_page
from .jsonio import InputError


def _not_found(what: str) -> tuple[int, str]:
    return 404, page("Not found", f"<h1>Not found</h1><p>{esc(what)}</p>")


MAX_TARGET_LENGTH = 2048
MAX_ID_DIGITS = 6


def _bounded_id(segment: str) -> bool:
    # ASCII digits only: str.isdigit also accepts forms int() rejects.
    return segment.isascii() and segment.isdigit() and len(segment) <= MAX_ID_DIGITS


def route(runs: tuple[SavedRun, ...], target: str) -> tuple[int, str]:
    """Resolve one dashboard path to a status and an HTML document."""
    if (
        len(target) > MAX_TARGET_LENGTH
        or not target.startswith("/")
        or target.startswith("//")
        or "\\" in target
        or any(ord(char) < 32 or ord(char) == 127 for char in target)
    ):
        return 400, page("Bad request", "<h1>Bad request</h1><p>Malformed path.</p>")
    parts = urlsplit(target)
    if parts.scheme or parts.netloc or parts.fragment:
        return 400, page("Bad request", "<h1>Bad request</h1><p>Malformed path.</p>")
    segments = [segment for segment in parts.path.split("/") if segment]
    if any(_bounded_id(segment) is False and segment.isascii() and segment.isdigit()
           for segment in segments):
        return 400, page("Bad request", "<h1>Bad request</h1><p>Malformed path.</p>")
    try:
        if not segments:
            return 200, index_page(runs)
        if segments[0] != "run" or len(segments) < 2 or not _bounded_id(segments[1]):
            return _not_found("That dashboard page does not exist.")
        run_index = int(segments[1])
        if run_index >= len(runs):
            return _not_found("That saved run does not exist.")
        run = runs[run_index]
        if len(segments) == 2:
            outcome = parse_qs(parts.query).get("outcome", [None])[0]
            return 200, run_page(run_index, run, outcome=outcome)
        if len(segments) in (4, 5) and segments[2] == "check" and _bounded_id(segments[3]):
            position = int(segments[3])
            if position >= len(run.findings):
                return _not_found("That check does not exist in this saved run.")
            if len(segments) == 4:
                return 200, check_page(run_index, run, position)
            if segments[4] == "replay":
                return 200, replay_page(run_index, run, position)
        return _not_found("That dashboard page does not exist.")
    except InputError as exc:
        return 400, page("Bad request", f"<h1>Bad request</h1><p>{esc(exc)}</p>")
