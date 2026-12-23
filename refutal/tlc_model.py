"""Declarative reviewed standalone TLA+ model inputs."""

from dataclasses import dataclass
from pathlib import PureWindowsPath
import re

from .jsonio import InputError
from .tlc_options import TlcOptions

_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*", re.ASCII)
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,79}", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)


def sha256_pin(raw: object, label: str) -> str:
    if not isinstance(raw, str) or _SHA256.fullmatch(raw) is None:
        raise InputError(f"TLC {label} must be a 64-digit lowercase SHA-256")
    return raw


def _model_path(raw: object, suffix: str) -> str:
    if not isinstance(raw, str) or len(raw) > 240 or _PATH.fullmatch(raw) is None:
        raise InputError(f"TLC model path must be a portable relative {suffix} file")
    for part in raw.split("/"):
        if part.endswith(".") or PureWindowsPath(part).is_reserved():
            raise InputError("TLC model path contains a platform-reserved component")
    stem = raw.rsplit("/", 1)[-1].removesuffix(suffix)
    if not raw.endswith(suffix) or _IDENTIFIER.fullmatch(stem) is None:
        raise InputError(f"TLC model path must end in a plain identifier and {suffix}")
    return raw


@dataclass(frozen=True)
class TlcModel:
    spec: str
    config: str
    spec_sha256: str
    config_sha256: str
    options: TlcOptions


def parse_tlc_model(raw: object) -> TlcModel:
    required = {"spec", "config", "spec_sha256", "config_sha256"}
    if not isinstance(raw, dict) or not required <= raw.keys() <= required | {"timeout"}:
        raise InputError("TLC model requires spec, config and their SHA-256 pins; only timeout is optional")
    return TlcModel(
        _model_path(raw["spec"], ".tla"), _model_path(raw["config"], ".cfg"),
        sha256_pin(raw["spec_sha256"], "spec_sha256"), sha256_pin(raw["config_sha256"], "config_sha256"),
        TlcOptions(**({"timeout": raw["timeout"]} if "timeout" in raw else {})),
    )
