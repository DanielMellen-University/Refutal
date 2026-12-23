"""Declarative configuration for one reviewed, standalone Rust source."""

from dataclasses import dataclass
from pathlib import PureWindowsPath
import re
from typing import Any

from .jsonio import InputError
from .kani_options import KaniOptions

_RUST_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*\.rs", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)


@dataclass(frozen=True)
class KaniModel:
    source: str
    sha256: str
    options: KaniOptions


def parse_kani_model(raw: Any) -> KaniModel:
    if not isinstance(raw, dict) or not {"source", "sha256"} <= raw.keys() <= {
        "source", "sha256", "unwind", "timeout",
    }:
        raise InputError("Kani model requires source and sha256, with optional unwind and timeout")
    source, digest = raw["source"], raw["sha256"]
    if not isinstance(source, str) or len(source) > 240 or _RUST_PATH.fullmatch(source) is None:
        raise InputError("Kani source must be a portable relative .rs file below the configuration")
    if any(part.endswith(".") or PureWindowsPath(part).is_reserved() for part in source.split("/")):
        raise InputError("Kani source path contains a platform-reserved component")
    if not isinstance(digest, str) or _SHA256.fullmatch(digest) is None:
        raise InputError("Kani sha256 must be a 64-digit lowercase SHA-256 of the reviewed Rust source")
    return KaniModel(source, digest, KaniOptions(**{key: raw[key] for key in ("unwind", "timeout") if key in raw}))
