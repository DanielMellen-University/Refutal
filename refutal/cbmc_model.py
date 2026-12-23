"""Declarative specification of a standalone, reviewed C model."""

from dataclasses import dataclass
from pathlib import PureWindowsPath
import re
from typing import Any

from .cbmc_options import CbmcOptions
from .jsonio import InputError

_C_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*\.c", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)
_MAX_SOURCE_PATH = 240


@dataclass(frozen=True)
class CbmcModel:
    source: str
    sha256: str
    options: CbmcOptions


def parse_cbmc_model(raw: Any) -> CbmcModel:
    if not isinstance(raw, dict) or not {"source", "sha256"} <= raw.keys() <= {
        "source", "sha256", "unwind", "checks", "timeout",
    }:
        raise InputError("CBMC model requires source and sha256, with optional unwind, checks and timeout")
    source, digest = raw["source"], raw["sha256"]
    if not isinstance(source, str) or len(source) > _MAX_SOURCE_PATH or _C_PATH.fullmatch(source) is None:
        raise InputError("CBMC source must be a portable relative .c path below the configuration")
    if any(part.endswith(".") or PureWindowsPath(part).is_reserved() for part in source.split("/")):
        raise InputError("CBMC source path contains a platform-reserved component")
    if not isinstance(digest, str) or _SHA256.fullmatch(digest) is None:
        raise InputError("CBMC sha256 must be a 64-digit lowercase SHA-256 of the reviewed C source")
    options = {key: raw[key] for key in ("unwind", "timeout") if key in raw}
    if "checks" in raw:
        if not isinstance(raw["checks"], list):
            raise InputError("CBMC checks must be an array")
        options["checks"] = tuple(raw["checks"])
    return CbmcModel(source, digest, CbmcOptions(**options))
