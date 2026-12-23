"""Distinguish verified properties, real counterexamples, and incomplete runs."""

from dataclasses import dataclass

from .cbmc_output import CbmcOutput, CbmcProperty
from .jsonio import InputError


@dataclass(frozen=True)
class CbmcVerdict:
    status: str
    reason: str
    failed: CbmcProperty | None = None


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
    if any("unwind" in prop.identifier.split(".") or "unwinding assertion" in prop.description.lower()
           for prop in failed):
        return CbmcVerdict("skip", f"CBMC reached the configured unwind limit of {unwind}")
    if failed:
        return CbmcVerdict("fail", f"CBMC reported a counterexample at unwind {unwind}", failed[0])
    if any(prop.status in ("UNKNOWN", "NOT CHECKED") for prop in output.properties):
        return CbmcVerdict("skip", f"CBMC left properties unchecked at unwind {unwind}")
    proved = sum(prop.status == "SUCCESS" for prop in output.properties)
    if not proved:
        return CbmcVerdict("skip", "CBMC reported no successfully checked properties")
    return CbmcVerdict("pass", f"CBMC verified {proved} properties at unwind {unwind}")
