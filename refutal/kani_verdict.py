"""Normalize only complete, consistent Kani verification results."""

from dataclasses import dataclass
import re

from .cbmc_verdict import is_unwind_property
from .jsonio import InputError
from .kani_output import KaniEnvelope, object_record
from .kani_properties import KaniProperty, property_id, read_properties

_COLOR = re.compile(r"\x1b\[[0-9;]{0,32}m")
_CHECK = re.compile(r"^Check [1-9][0-9]{0,5}: (.{1,400})$")
_STATUS_SUCCESS = re.compile(r"^[ \t]*-[ \t]*Status:[ \t]*SUCCESS[ \t]*$")


@dataclass(frozen=True)
class KaniVerdict:
    status: str
    reason: str
    failure: KaniProperty | None = None
    playback_available: bool = False


def _is_unwind(prop: KaniProperty) -> bool:
    return prop.kind in ("unwind", "recursion") or is_unwind_property(prop.identifier)


def _has_substantive_success(transcript: str, expected_success: int) -> bool:
    # Export v0.1.0 counts successes without identities. The official regular
    # display supplies identity only to exclude unwind-only/vacuous evidence.
    lines = _COLOR.sub("", transcript).splitlines()
    seen = []
    for first, status in zip(lines, lines[1:]):
        check = _CHECK.fullmatch(first)
        if not check or not _STATUS_SUCCESS.fullmatch(status):
            continue
        try:
            identifier = property_id(check.group(1))
        except InputError:
            continue
        seen.append(identifier)
    return (
        len(seen) == expected_success == len(set(seen))
        and any(not is_unwind_property(name) and "cover" not in name.rsplit(".", 2)[-2:-1] for name in seen)
    )


def classify_kani(export: KaniEnvelope, exit_code: int, stdout: str, unwind: int) -> KaniVerdict:
    outcome = object_record(export.harness.get("outcome"), "harness outcome")
    if outcome.get("kind") == "TIMEOUT":
        return KaniVerdict("skip", f"Kani timed out at unwind {unwind}")
    if outcome.get("kind") != "COMPLETED":
        raise InputError("Kani did not complete the harness verification")
    verdict = outcome.get("verdict")
    if (exit_code, verdict) not in ((0, "SUCCESS"), (1, "FAILURE")):
        raise InputError("Kani export verdict contradicts its process exit code")
    properties = read_properties(export, verdict)
    if verdict == "SUCCESS":
        if properties.failures or export.harness.get("failure_kind") != "NONE":
            raise InputError("Kani successful verdict contradicts its property results")
        if properties.incomplete or properties.success == 0 or not _has_substantive_success(stdout, properties.success):
            return KaniVerdict("skip", f"Kani did not establish reachable, complete checks at unwind {unwind}")
        count = properties.success
        return KaniVerdict("pass", f"Kani verified {count} {'check' if count == 1 else 'checks'} at unwind {unwind}")
    if not properties.failures or export.harness.get("failure_kind") not in ("PANICS_ONLY", "OTHER"):
        raise InputError("Kani failing verdict is missing an ordinary property or unwind failure")
    ordinary = tuple(prop for prop in properties.failures if not _is_unwind(prop))
    if not ordinary:
        return KaniVerdict("skip", f"Kani reached the configured unwind limit of {unwind}")
    scope = "; verification is incomplete" if properties.incomplete or len(ordinary) != len(properties.failures) else ""
    playback_available = (
        len(ordinary) == 1 and ordinary[0].trace_available
        and properties.concrete_generated and properties.cover_count == 0
    )
    return KaniVerdict("fail", f"Kani reported a counterexample at unwind {unwind}{scope}",
                       ordinary[0], playback_available)
