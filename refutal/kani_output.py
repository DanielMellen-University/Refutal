"""Validate the Kani 0.69 release's structured export and exact harness identity."""

from dataclasses import dataclass
import re
from typing import Any

from .jsonio import InputError
from .kani_options import CRATE_NAME, KANI_VERSION

SCHEMA = "0.1.0"
_TARGET = re.compile(r"[a-z0-9_]+(?:-[a-z0-9_]+){1,7}", re.ASCII)
_CHECKS_ON = ("memory_safety", "overflow", "unwinding", "undefined_function", "assertion_reach_checks", "assert_contracts")
_CHECKS_OFF = ("ignore_global_asm", "extra_pointer_checks", "prove_safety_only")


@dataclass(frozen=True)
class KaniEnvelope:
    target: str
    harness: dict
    summary: dict


def object_record(raw: Any, label: str) -> dict:
    if not isinstance(raw, dict):
        raise InputError(f"invalid Kani {label} record")
    return raw


def strict_count(value: Any, label: str, maximum: int = 10_000) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise InputError(f"invalid Kani {label} count")
    return value


def export_target(value: Any) -> str:
    if not isinstance(value, str) or len(value) > 100 or _TARGET.fullmatch(value) is None:
        raise InputError("invalid Kani target triple")
    return value


def decode_envelope(raw: Any, name: str, unwind: int) -> KaniEnvelope:
    doc = object_record(raw, "export")
    if doc.get("schema_version") != SCHEMA or doc.get("run_state") != "COMPLETE":
        raise InputError("unsupported or incomplete Kani verification export")
    if object_record(doc.get("outcome"), "run outcome").get("kind") != "COMPLETED":
        raise InputError("Kani did not complete the selected verification run")
    if object_record(doc.get("tools"), "tools").get("kani") != KANI_VERSION:
        raise InputError(f"Kani export must describe supported version {KANI_VERSION}")

    target = export_target(doc.get("target"))
    selected = object_record(doc.get("harness_selection"), "harness selection")
    if (
        selected.get("requested_filters") != [name] or selected.get("exact") is not True
        or selected.get("unmatched_filters") != [] or strict_count(selected.get("matched_count"), "selected harness") != 1
    ):
        raise InputError("Kani export does not describe exactly the requested harness")
    config = object_record(doc.get("configuration"), "configuration")
    checks = object_record(config.get("checks"), "check settings")
    if (
        any(checks.get(key) is not True for key in _CHECKS_ON)
        or any(checks.get(key) is not False for key in _CHECKS_OFF)
        or config.get("cbmc_args") != [] or config.get("coverage_enabled") is not False
    ):
        raise InputError("Kani export indicates changed verification settings")

    rows = doc.get("harnesses")
    if not isinstance(rows, list) or len(rows) != 1:
        raise InputError("Kani export requires one completed harness record")
    harness = object_record(rows[0], "harness")
    if (
        harness.get("name") != name or harness.get("crate_name") != CRATE_NAME
        or strict_count(harness.get("resolved_unwind"), "unwind bound", 64) != unwind
        or harness.get("is_automatically_generated") is not False or harness.get("contract") is not None
        or harness.get("has_loop_contracts") is not False or harness.get("has_refcount_caveat") is not False
    ):
        raise InputError("Kani harness identity or verified bound does not match configuration")
    attrs = object_record(harness.get("attributes"), "proof attributes")
    if (
        attrs.get("kind") != "Proof" or attrs.get("should_panic") is not False
        or attrs.get("solver") is not None or attrs.get("unwind_value") is not None
        or attrs.get("stubs") != [] or attrs.get("verified_stubs") != []
    ):
        raise InputError("Kani export indicates out-of-scope proof attributes")
    return KaniEnvelope(target, harness, object_record(doc.get("summary"), "summary"))
