"""Validate structured property accounting for one completed Kani proof."""

from dataclasses import dataclass
import re
from typing import Any

from .jsonio import InputError
from .kani_output import KaniEnvelope, object_record, strict_count

_MAX_PROPERTIES = 512
_IDENTIFIER = re.compile(r"[A-Za-z0-9_.$:<>,{}\[\]&*+ =;'-]{1,400}", re.ASCII)
_AUXILIARY = ("unreachable", "undetermined", "error", "unknown", "other")


def property_id(value: Any) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise InputError("invalid Kani property identifier")
    return value


def property_text(value: Any) -> str:
    if not isinstance(value, str) or not value or len(value) > 1024 or not value.isprintable():
        raise InputError("invalid Kani property description")
    return value


def source_line(file: Any, value: Any) -> int | None:
    if not isinstance(file, str):
        return None
    portable = file.replace("\\", "/")
    if portable != "src/lib.rs" and not portable.endswith("/src/lib.rs"):
        return None
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 7:
        value = int(value)
    return value if type(value) is int and 1 <= value <= 1_000_000 else None


@dataclass(frozen=True)
class KaniProperty:
    identifier: str
    kind: str
    description: str
    line: int | None
    trace_available: bool


@dataclass(frozen=True)
class KaniProperties:
    success: int
    failures: tuple[KaniProperty, ...]
    incomplete: bool
    concrete_generated: bool
    cover_count: int


def _identifier_list(raw: Any) -> tuple[str, ...]:
    if not isinstance(raw, list) or len(raw) > _MAX_PROPERTIES:
        raise InputError("invalid Kani property identifier list")
    values = tuple(property_id(item) for item in raw)
    if len(set(values)) != len(values):
        raise InputError("duplicate Kani property identifier")
    return values


def read_properties(source: KaniEnvelope, verdict: str) -> KaniProperties:
    h = source.harness
    checks = object_record(h.get("checks"), "checks")
    covers = object_record(h.get("covers"), "covers")
    success = strict_count(checks.get("success"), "successful property", _MAX_PROPERTIES)
    total = strict_count(checks.get("total"), "total property", _MAX_PROPERTIES)
    cover_total = strict_count(covers.get("total"), "cover", _MAX_PROPERTIES)
    failed_ids = _identifier_list(checks.get("failure"))
    other = checks.get("other")
    if not isinstance(other, list) or len(other) > _MAX_PROPERTIES:
        raise InputError("invalid Kani unknown-status property list")
    extras = tuple(_identifier_list(checks.get(k)) for k in _AUXILIARY if k != "other")
    if total != success + len(failed_ids) + sum(map(len, extras)) + len(other):
        raise InputError("Kani property counts disagree with the reported statuses")
    if checks["error"] or h.get("failure_kind") == "ERROR" or h.get("unsupported_constructs") != []:
        raise InputError("Kani reported an unsupported or erroneous property")
    nfailed = strict_count(h.get("n_failed"), "failed property", _MAX_PROPERTIES)
    if nfailed != len(failed_ids) or strict_count(h.get("n_properties"), "harness property") != total + cover_total:
        raise InputError("Kani harness counts disagree with property details")
    summary = source.summary
    expected = {"total": 1, "successful": int(verdict == "SUCCESS"), "failed": int(verdict == "FAILURE"),
                "checks_total": total, "checks_success": success, "covers_total": cover_total}
    for key, count in expected.items():
        if strict_count(summary.get(key), f"summary {key}") != count:
            raise InputError("Kani run summary disagrees with its harness outcome")
    if strict_count(summary.get("covers_satisfied"), "satisfied cover") > cover_total:
        raise InputError("Kani cover summary exceeds the reported cover count")
    if type(h.get("generated_concrete_test")) is not bool:
        raise InputError("invalid Kani concrete playback indicator")
    results = h.get("failed_properties")
    if not isinstance(results, list) or len(results) != nfailed:
        raise InputError("Kani failure descriptions do not match the failed property count")
    failures = tuple(_parse_failure(row) for row in results)
    if {prop.identifier for prop in failures} != set(failed_ids):
        raise InputError("Kani failure descriptions disagree with property identifiers")
    incomplete = bool(any(extras) or other or cover_total or h.get("warnings_truncated") != 0)
    return KaniProperties(success, failures, incomplete, h["generated_concrete_test"], cover_total)


def _parse_failure(raw: Any) -> KaniProperty:
    row = object_record(raw, "failed property")
    if row.get("status") != "FAILURE" or type(row.get("trace_available")) is not bool:
        raise InputError("Kani failed property has an invalid status or trace availability")
    return KaniProperty(
        property_id(row.get("id")), property_id(row.get("class")), property_text(row.get("description")),
        source_line(row.get("file"), row.get("line")), row["trace_available"],
    )
