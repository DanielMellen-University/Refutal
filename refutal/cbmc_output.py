"""Read CBMC's JSON UI without interpreting process logs as a verdict."""

from dataclasses import dataclass
from typing import Any

from .cbmc_location import ModelLocation, model_location
from .cbmc_trace import trace_text
from .jsonio import InputError, decode_json

MAX_PROPERTIES = 256
_MAX_RECORDS = 4096
_STATUSES = {"SUCCESS", "FAILURE", "UNKNOWN", "NOT CHECKED", "UNREACHABLE", "ERROR"}


@dataclass(frozen=True)
class CbmcProperty:
    identifier: str
    description: str
    status: str
    location: ModelLocation | None
    trace: Any


@dataclass(frozen=True)
class CbmcOutput:
    program: str
    status: str
    properties: tuple[CbmcProperty, ...]


def decode_cbmc_output(output: str, source: str) -> CbmcOutput:
    try:
        records = decode_json(output.encode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise InputError("CBMC did not return a complete valid JSON document") from exc
    if not isinstance(records, list) or not 1 <= len(records) <= _MAX_RECORDS:
        raise InputError("CBMC JSON must contain a bounded array of records")
    program, status, properties = None, None, None
    for row in records:
        if not isinstance(row, dict):
            raise InputError("invalid CBMC JSON record")
        if row.get("messageType") == "ERROR":
            raise InputError("CBMC reported a tool error")
        if "program" in row:
            if program is not None:
                raise InputError("CBMC returned duplicate program records")
            program = trace_text(row["program"], "program version")
        if "cProverStatus" in row:
            if status is not None:
                raise InputError("CBMC returned duplicate verification status records")
            status = trace_text(row["cProverStatus"], "verification status")
        if "result" in row:
            if properties is not None or not isinstance(row["result"], list) or len(row["result"]) > MAX_PROPERTIES:
                raise InputError("CBMC must return one bounded property list")
            properties = _parse_properties(row["result"], source)
    if program is None or status is None or properties is None:
        raise InputError("CBMC JSON is missing the program, property results, or verdict")
    return CbmcOutput(program, status, properties)


def _parse_properties(rows: list, source: str) -> tuple[CbmcProperty, ...]:
    parsed = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise InputError("invalid CBMC property result")
        identifier = trace_text(row.get("property"), "property ID")
        status = trace_text(row.get("status"), "property status")
        if identifier in seen:
            raise InputError("duplicate CBMC property result")
        if status not in _STATUSES:
            raise InputError("unknown CBMC property status")
        seen.add(identifier)
        parsed.append(CbmcProperty(
            identifier, trace_text(row.get("description"), "property description"), status,
            model_location(row.get("sourceLocation"), source), row.get("trace"),
        ))
    return tuple(parsed)
