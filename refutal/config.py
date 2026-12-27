"""Declarative verification configuration. Repository names are metadata."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
import tomllib
from typing import Any

from .cbmc_model import CbmcModel, parse_cbmc_model
from .fuzz_model import FuzzModel, parse_fuzz_model
from .jsonio import InputError, decode_json, read_document
from .kani_model import KaniModel, parse_kani_model
from .manifest import Case, parse_manifest, parse_name
from .tlc_model import TlcModel, parse_tlc_model

_CBMC_REPOS = {"danielmellen-university/relic", "danielmellen-university/wiretap"}
_KANI_REPOS = {f"danielmellen-university/{name}" for name in ("bedrock", "ballot", "silicon")}
_REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")


@dataclass(frozen=True)
class ConfiguredCheck:
    target: str
    case: Case
    cbmc: CbmcModel | None = None
    kani: KaniModel | None = None
    tla: TlcModel | None = None
    fuzz: FuzzModel | None = None


def parse_config(raw: Any) -> tuple[ConfiguredCheck, ...]:
    if not isinstance(raw, dict) or set(raw) != {"version", "targets", "checks"}:
        raise InputError("config must contain exactly version, targets and checks")
    targets = raw["targets"]
    if not isinstance(targets, list) or not 1 <= len(targets) <= 256:
        raise InputError("targets must be an array of 1 to 256 target tables")
    repos = {}
    for target in targets:
        if not isinstance(target, dict) or set(target) != {"name", "repo"}:
            raise InputError("target must contain name and repo")
        name = parse_name(target["name"])
        repo = target["repo"]
        if not isinstance(repo, str) or _REPO.fullmatch(repo) is None:
            raise InputError(f"target {name!r} repo must be in owner/name form")
        if name in repos:
            raise InputError(f"duplicate target {name!r}")
        repos[name] = repo

    checks = raw["checks"]
    if not isinstance(checks, list) or not 1 <= len(checks) <= 256:
        raise InputError("checks must be an array of 1 to 256 check tables")
    normalized_cases, target_repos, models, rust_models, tla_models, fuzz_models = [], [], [], [], [], []
    for index, check in enumerate(checks):
        if not isinstance(check, dict) or not set(check) <= {"name", "target", "adapter", "trace", "rules", "skip", "cbmc", "kani", "tla", "fuzz"}:
            raise InputError(f"check {index}: unknown field or not a table")
        target = check.get("target")
        if not isinstance(target, str) or target not in repos:
            raise InputError(f"check {index}: target must refer to a configured target name")
        if "cbmc" in check:
            if check.get("adapter") != "cbmc" or repos[target].lower() not in _CBMC_REPOS:
                raise InputError(f"check {index}: CBMC models require a Relic or Wiretap C target")
            models.append(parse_cbmc_model(check["cbmc"]))
        else:
            models.append(None)
        if "kani" in check:
            if check.get("adapter") != "kani" or repos[target].lower() not in _KANI_REPOS:
                raise InputError(f"check {index}: Kani models require a Bedrock, Ballot or Silicon Rust target")
            rust_models.append(parse_kani_model(check["kani"]))
        else:
            rust_models.append(None)
        if "tla" in check:
            if check.get("adapter") != "tla":
                raise InputError(f"check {index}: TLC models require the tla adapter")
            tla_models.append(parse_tlc_model(check["tla"]))
        else:
            tla_models.append(None)
        if "fuzz" in check:
            if check.get("adapter") != "fuzz":
                raise InputError(f"check {index}: fuzz harnesses require the fuzz adapter")
            fuzz_models.append(parse_fuzz_model(check["fuzz"]))
        else:
            fuzz_models.append(None)
        fields = {key: val for key, val in check.items() if key not in ("target", "rules", "cbmc", "kani", "tla", "fuzz")}
        if "rules" in check:
            fields["checks"] = check["rules"]
        normalized_cases.append(fields)
        target_repos.append(repos[target])
    cases = parse_manifest({"version": raw["version"], "cases": normalized_cases})
    return tuple(ConfiguredCheck(repo, case, c, rust, tla, fuzz) for repo, case, c, rust, tla, fuzz in zip(
        target_repos, cases, models, rust_models, tla_models, fuzz_models,
    ))


def read_config(path: Path) -> tuple[ConfiguredCheck, ...]:
    data = read_document(path)
    try:
        config = tomllib.loads(data.decode("utf-8"))
        # Configured values can enter a JSON witness. Enforce the same limits
        # as replay, including integer digits inside nested rule parameters.
        normalized = json.dumps(config, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        return parse_config(decode_json(normalized.encode("utf-8")))
    except (ValueError, TypeError, RecursionError) as exc:
        raise InputError(f"{path}: {exc}") from exc
