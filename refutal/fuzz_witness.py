"""Replayable fuzz counterexamples: stored input, harness, command and metadata."""

import base64
from dataclasses import dataclass, replace
import binascii
import hashlib
from typing import Any

from .fuzz_commands import replay_template
from .fuzz_model import ENGINES, LANGUAGES, MAX_INPUT_BYTES, FuzzModel, parse_fuzz_model
from .fuzz_source import MAX_HARNESS_BYTES, verify_harness_bytes
from .jsonio import InputError
from .manifest import parse_name

_KEYS = {
    "version", "kind", "case", "language", "engine", "seed", "time_budget", "max_len", "source", "sha256",
    "source_b64", "input_b64", "original_b64", "input_sha256", "minimized", "minimizer", "failure",
    "fuzz_command", "replay_command", "executions", "violation",
}
MAX_STORED_INPUT = MAX_INPUT_BYTES * 16


@dataclass(frozen=True)
class FuzzCounterexample:
    case: str
    model: FuzzModel
    engine: str
    source: bytes
    data: bytes
    original: bytes
    minimizer: str
    failure: str
    fuzz_command: tuple[str, ...]
    executions: int


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _unb64(value: Any, label: str, limit: int) -> bytes:
    if not isinstance(value, str) or len(value) > 2 * limit + 4:
        raise InputError(f"fuzz counterexample {label} must be bounded base64 text")
    try:
        data = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InputError(f"fuzz counterexample {label} is not valid base64") from exc
    if len(data) > limit:
        raise InputError(f"fuzz counterexample {label} exceeds {limit} bytes")
    return data


def _portable(argv: tuple[str, ...]) -> list[str]:
    """Drop job-directory prefixes so stored commands do not leak scratch paths."""
    result = []
    for index, arg in enumerate(argv):
        if index == 0:
            result.append(arg.replace("\\", "/").rsplit("/", 1)[-1])
        else:
            result.append(arg)
    return result


def build_fuzz_witness(found: FuzzCounterexample) -> dict:
    model = replace(found.model, engine=found.engine)
    return {
        "version": 1,
        "kind": "fuzz",
        "case": found.case,
        "language": model.language,
        "engine": found.engine,
        "seed": model.seed,
        "time_budget": model.time_budget,
        "max_len": model.max_len,
        "source": model.source,
        "sha256": model.sha256,
        "source_b64": _b64(found.source),
        "input_b64": _b64(found.data),
        "original_b64": _b64(found.original),
        "input_sha256": hashlib.sha256(found.data).hexdigest(),
        "minimized": len(found.data) < len(found.original),
        "minimizer": found.minimizer,
        "failure": found.failure,
        "fuzz_command": _portable(found.fuzz_command),
        "replay_command": list(replay_template(found.engine)),
        "executions": found.executions,
        "violation": {
            "step": 0,
            "invariant": "crash",
            "detail": f"{found.engine} found a failing input of {len(found.data)} bytes: {found.failure}",
        },
    }


def parse_fuzz_witness(raw: Any) -> tuple[FuzzCounterexample, dict]:
    if not isinstance(raw, dict) or set(raw) != _KEYS or type(raw["version"]) is not int or raw["version"] != 1:
        raise InputError("invalid fuzz counterexample schema")
    if raw["kind"] != "fuzz":
        raise InputError("invalid fuzz counterexample kind")
    case = parse_name(raw["case"])
    engine = raw["engine"]
    if not isinstance(engine, str) or engine not in ENGINES or engine == "auto":
        raise InputError("fuzz counterexample engine is invalid")
    if raw["language"] not in LANGUAGES:
        raise InputError("fuzz counterexample language is invalid")
    model = parse_fuzz_model({
        "source": raw["source"], "sha256": raw["sha256"], "language": raw["language"], "engine": engine,
        "seed": raw["seed"], "time_budget": raw["time_budget"], "max_len": raw["max_len"],
    })
    source = verify_harness_bytes(_unb64(raw["source_b64"], "source", MAX_HARNESS_BYTES), model.sha256)
    data = _unb64(raw["input_b64"], "input", MAX_STORED_INPUT)
    original = _unb64(raw["original_b64"], "original input", MAX_STORED_INPUT)
    if raw["input_sha256"] != hashlib.sha256(data).hexdigest():
        raise InputError("fuzz counterexample input does not match its SHA-256")
    if type(raw["minimized"]) is not bool or raw["minimized"] != (len(data) < len(original)):
        raise InputError("fuzz counterexample minimization flag disagrees with the stored inputs")
    for key in ("minimizer", "failure"):
        if not isinstance(raw[key], str) or not raw[key] or len(raw[key]) > 400:
            raise InputError(f"fuzz counterexample {key} must be a short nonempty string")
    for key in ("fuzz_command", "replay_command"):
        value = raw[key]
        if not isinstance(value, list) or not 1 <= len(value) <= 32 or not all(isinstance(a, str) for a in value):
            raise InputError(f"fuzz counterexample {key} must be a short argument list")
    if tuple(raw["replay_command"]) != replay_template(engine):
        raise InputError("fuzz counterexample replay command does not match its engine")
    if type(raw["executions"]) is not int or raw["executions"] < 0:
        raise InputError("fuzz counterexample executions must be a nonnegative integer")
    found = FuzzCounterexample(
        case, model, engine, source, data, original, raw["minimizer"], raw["failure"],
        tuple(raw["fuzz_command"]), raw["executions"],
    )
    if build_fuzz_witness(found)["violation"] != raw["violation"]:
        raise InputError("fuzz counterexample violation does not match its stored failure")
    return found, raw
