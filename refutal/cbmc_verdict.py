"""Distinguish verified properties, real counterexamples, and incomplete runs."""

from dataclasses import dataclass

from .cbmc_output import CbmcOutput, CbmcProperty
from .jsonio import InputError


@dataclass(frozen=True)
class CbmcVerdict:
    status: str
    reason: str
    failed: CbmcProperty | None = None
    scope_note: str | None = None


def is_unwind_property(identifier: str, description: str) -> bool:
    return "unwind" in identifier.split(".") or "unwinding assertion" in description.lower()


def classify_cbmc(output: CbmcOutput, exit_code: int, unwind: int) -> CbmcVerdict:
    if any(prop.status == "ERROR" for prop in output.properties):
        raise InputError("CBMC failed to check a model property")
    if (exit_code, output.status) == (5, "inconclusive"):
        return CbmcVerdict("skip", f"CBMC was inconclusive at unwind {unwind}")
    if (exit_code, output.status) not in ((0, "success"), (10, "failure")):
        raise InputError("CBMC process exit and verification verdict disagree")
    failed = [prop for prop in output.properties if prop.status == "FAILURE"]
    if bool(failed) != (exit_code == 10):
        raise InputError("CBMC property results and verification verdict disagree")
    unwind_failed = any(is_unwind_property(prop.identifier, prop.description) for prop in failed)
    failures = [prop for prop in failed if not is_unwind_property(prop.identifier, prop.description)]
    if failures:
        note = f"other execution paths reached unwind {unwind}, so verification is incomplete" if unwind_failed else None
        return CbmcVerdict("fail", f"CBMC reported a counterexample at unwind {unwind}", failures[0], note)
    if unwind_failed:
        return CbmcVerdict("skip", f"CBMC reached the configured unwind limit of {unwind}")
    if any(prop.status in ("UNKNOWN", "NOT CHECKED") for prop in output.properties):
        return CbmcVerdict("skip", f"CBMC left properties unchecked at unwind {unwind}")
    proved = sum(
        prop.status == "SUCCESS" and not is_unwind_property(prop.identifier, prop.description)
        for prop in output.properties
    )
    if not proved:
        return CbmcVerdict("skip", "CBMC reported no successfully checked model properties beyond unwind checks")
    return CbmcVerdict("pass", f"CBMC verified {proved} properties at unwind {unwind}")
