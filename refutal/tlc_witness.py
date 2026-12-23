"""Portable TLC failure evidence; replay validates data and never launches Java."""

from dataclasses import asdict
import re

from .jsonio import InputError
from .manifest import parse_name
from .runner import Result, Violation
from .tlc_model import TlcModel, sha256_pin
from .tlc_options import TlcOptions
from .tlc_run import TlcRecord
from .tlc_states import NAME, MAX_STATES, MAX_VARIABLES, action_text, value_text, variable_name

_FIELDS = {"version", "kind", "case", "model", "classification", "states", "terminal", "violation"}
_KINDS = {"invariant", "property", "deadlock", "liveness"}
_PROPERTY = re.compile(NAME, re.ASCII)


def build_tlc_witness(model: TlcModel, record: TlcRecord) -> dict:
    failure, result = record.failure, record.result
    if result.status != "fail" or result.violation is None or failure is None or record.jar_sha256 is None:
        raise ValueError("only completed TLC counterexamples have witnesses")
    return {
        "version": 1,
        "kind": "tlc",
        "case": result.name,
        "model": {
            "spec_sha256": model.spec_sha256, "config_sha256": model.config_sha256,
            "jar_sha256": record.jar_sha256, "timeout": model.options.timeout,
        },
        "classification": failure.kind,
        "states": failure.trace.deltas(),
        "terminal": asdict(failure.trace.end) if failure.trace.end is not None else None,
        "violation": asdict(result.violation),
    }


def restore_states(rows: object) -> list[dict[str, str]]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_STATES:
        raise InputError("TLC witness must contain a bounded sequence of states")
    current: dict[str, str] = {}
    restored = []
    for index, row in enumerate(rows):
        if (
            not isinstance(row, dict) or set(row) != {"index", "action", "changed"}
            or type(row["index"]) is not int or row["index"] != index
            or not isinstance(row["changed"], dict) or len(row["changed"]) > MAX_VARIABLES
        ):
            raise InputError("TLC witness state is malformed, out of order or oversized")
        action_text(row["action"])
        delta = {variable_name(key): value_text(value) for key, value in row["changed"].items()}
        if index == 0 and not delta:
            raise InputError("TLC witness initial state cannot be empty")
        if index and (not delta.keys() <= current.keys() or any(current[name] == val for name, val in delta.items())):
            raise InputError("TLC witness delta has new or unchanged variables")
        current.update(delta)
        restored.append(dict(current))
    return restored


def _terminal(raw: object, size: int, kind: str) -> None:
    if kind != "liveness":
        if raw is not None:
            raise InputError("only liveness witnesses can contain terminal loop metadata")
        return
    if (
        not isinstance(raw, dict) or set(raw) != {"kind", "index"} or raw["kind"] not in ("loop", "stutter")
        or type(raw["index"]) is not int or not 0 <= raw["index"] < size
        or (raw["kind"] == "stutter" and raw["index"] != size - 1)
    ):
        raise InputError("TLC liveness witness needs a valid loop or stutter end")


def replay_tlc(raw: object) -> Result:
    if (
        not isinstance(raw, dict) or set(raw) != _FIELDS or type(raw["version"]) is not int
        or raw["version"] != 1 or raw["kind"] != "tlc"
    ):
        raise InputError("invalid TLC witness schema")
    case = parse_name(raw["case"])
    try:
        case.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise InputError("invalid Unicode in TLC witness case") from exc
    provenance = raw["model"]
    if not isinstance(provenance, dict) or set(provenance) != {"spec_sha256", "config_sha256", "jar_sha256", "timeout"}:
        raise InputError("TLC witness model provenance is incomplete")
    for key in ("spec_sha256", "config_sha256", "jar_sha256"):
        sha256_pin(provenance[key], key)
    TlcOptions(provenance["timeout"])
    size = len(restore_states(raw["states"]))
    kind = raw["classification"]
    if not isinstance(kind, str) or kind not in _KINDS:
        raise InputError("unknown TLC counterexample classification")
    _terminal(raw["terminal"], size, kind)
    violation = raw["violation"]
    if not isinstance(violation, dict) or set(violation) != {"step", "invariant", "detail"}:
        raise InputError("invalid TLC witness violation")
    property_name = violation["invariant"]
    detail = f"TLC reported: {kind} counterexample in the configured model"
    if (
        not isinstance(property_name, str) or (
            _PROPERTY.fullmatch(property_name) is None and not (kind == "liveness" and property_name == "temporal properties")
        )
        or (kind == "deadlock" and property_name != "deadlock") or type(violation["step"]) is not int
        or violation["step"] != size - 1 or violation["detail"] != detail
    ):
        raise InputError("TLC witness violation disagrees with the recorded trace")
    return Result(case, "fail", size, Violation(size - 1, property_name, detail))
