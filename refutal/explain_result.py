"""Select and render explanations without checker or replay entry points."""

from .evidence import read_findings
from .explain_findings import from_finding
from .explanation import Explanation, render
from .explain_witness import cbmc, fuzz, kani, observed, tlc, witness_header
from .jsonio import InputError

MAX_EXPLANATION_BYTES = 256 * 1024
_PROJECTORS = {"observed": observed, "cbmc": cbmc, "kani": kani, "fuzz": fuzz, "tlc": tlc}


def witness_explanation(raw: object) -> Explanation:
    """Project one saved witness to steps, without replaying anything."""
    kind, name, hit = witness_header(raw)
    return _PROJECTORS[kind](raw, name, hit)


def explain_result(raw: object, *, check: str | None = None) -> str:
    if isinstance(raw, dict) and "case" in raw:
        kind, name, hit = witness_header(raw)
        if check is not None and check != name:
            raise InputError("no matching check in saved witness")
        return render(_PROJECTORS[kind](raw, name, hit))
    selected = [row for row in read_findings(raw) if check is None or row.check == check]
    if not selected:
        raise InputError("no matching checks in saved results")
    return "\n\n".join(render(from_finding(row)) for row in selected)


def explanation_payload(report: str) -> bytes:
    """Return identical bounded UTF-8 bytes for stdout and the sibling file."""
    payload = (report + "\n").encode("utf-8")
    if len(payload) > MAX_EXPLANATION_BYTES:
        raise InputError("explanation exceeds the 256 KiB output limit")
    return payload
