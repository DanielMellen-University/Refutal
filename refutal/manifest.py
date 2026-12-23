"""Strict versioned manifests; adapter entries do not execute commands."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .invariants import Invariant, parse_invariant
from .jsonio import InputError, load_json

PLANNED_ADAPTERS = frozenset({"cbmc", "kani", "tla", "fuzz"})


@dataclass(frozen=True)
class Case:
    name: str
    adapter: str
    trace: str | None = None
    checks: tuple[Invariant, ...] = ()
    skip: str | None = None


def parse_checks(raw: Any) -> tuple[Invariant, ...]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= 64:
        raise InputError("checks must be an array of 1 to 64 invariants")
    checks = tuple(parse_invariant(item) for item in raw)
    if len({item.name for item in checks}) != len(checks):
        raise InputError("invariant names must be unique within a case")
    return checks


def parse_name(raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip() or len(raw) > 120:
        raise InputError("case name must be a nonempty string of at most 120 characters")
    return raw


def parse_trace_path(raw: Any) -> str:
    if (
        not isinstance(raw, str)
        or not raw
        or "\\" in raw
        or ":" in raw
        or any(segment in ("", ".", "..") for segment in raw.split("/"))
        or any(ord(char) < 32 for char in raw)
    ):
        raise InputError("trace must be a relative path below the manifest, using / and no ..")
    return raw


def parse_manifest(raw: Any) -> tuple[Case, ...]:
    if not isinstance(raw, dict) or set(raw) != {"version", "cases"}:
        raise InputError("manifest must contain exactly version and cases")
    if type(raw["version"]) is not int or raw["version"] != 1:
        raise InputError("manifest version must be 1")
    rows = raw["cases"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 256:
        raise InputError("cases must be an array of 1 to 256 cases")
    cases = []
    for index, row in enumerate(rows):
        try:
            if not isinstance(row, dict):
                raise InputError("case must be an object")
            name, adapter = parse_name(row.get("name")), row.get("adapter")
            skip = row.get("skip")
            if "skip" in row and (not isinstance(skip, str) or not skip.strip()):
                raise InputError("skip must be a nonempty explanation")
            fields = set(row) - {"skip"}
            if adapter == "trace":
                if fields != {"name", "adapter", "trace", "checks"}:
                    raise InputError("trace case requires name, adapter, trace and checks")
                cases.append(Case(name, adapter, parse_trace_path(row["trace"]), parse_checks(row["checks"]), skip))
            elif isinstance(adapter, str) and adapter in PLANNED_ADAPTERS:
                if fields != {"name", "adapter"}:
                    raise InputError("planned adapter cases accept only name, adapter and optional skip")
                cases.append(Case(name, adapter, skip=skip))
            else:
                raise InputError(f"unknown adapter {adapter!r}")
        except InputError as exc:
            raise InputError(f"case {index}: {exc}") from exc
    if len({case.name for case in cases}) != len(cases):
        raise InputError("case names must be unique")
    return tuple(cases)


def read_manifest(path: Path) -> tuple[Case, ...]:
    raw = load_json(path)
    try:
        return parse_manifest(raw)
    except InputError as exc:
        raise InputError(f"{path}: {exc}") from exc


def resolve_trace(manifest_path: Path, trace: str) -> Path:
    try:
        root = manifest_path.parent.resolve()
        path = (root / trace).resolve()
    except (OSError, ValueError, RuntimeError) as exc:
        raise InputError(f"could not resolve trace {trace!r}: {exc}") from exc
    if not path.is_relative_to(root):
        raise InputError(f"trace {trace!r} resolves outside the manifest directory")
    return path
