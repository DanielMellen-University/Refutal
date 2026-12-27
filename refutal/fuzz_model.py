"""Declarative configuration for one reviewed fuzz harness."""

from dataclasses import dataclass
from pathlib import PureWindowsPath
import re
from typing import Any

from .jsonio import InputError

LANGUAGES = ("c", "cpp", "rust", "python")
ENGINES = ("auto", "builtin", "libfuzzer", "afl", "cargo-fuzz")
_SUFFIX = {"c": (".c",), "cpp": (".cc", ".cpp", ".cxx"), "rust": (".rs",), "python": (".py",)}
_ENGINE_LANGUAGES = {
    "auto": LANGUAGES,
    "builtin": LANGUAGES,
    "libfuzzer": ("c", "cpp"),
    "afl": ("c", "cpp"),
    "cargo-fuzz": ("rust",),
}
_PATH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)
DEFAULT_SEED = 1
MAX_SEED = 2**31 - 1
DEFAULT_TIME_BUDGET = 5
MAX_TIME_BUDGET = 120
DEFAULT_MAX_LEN = 64
MAX_INPUT_BYTES = 4096
_FIELDS = {"source", "sha256", "language", "engine", "seed", "time_budget", "max_len"}


@dataclass(frozen=True)
class FuzzModel:
    source: str
    sha256: str
    language: str
    engine: str = "auto"
    seed: int = DEFAULT_SEED
    time_budget: int = DEFAULT_TIME_BUDGET
    max_len: int = DEFAULT_MAX_LEN


def _integer(raw: Any, label: str, low: int, high: int) -> int:
    if type(raw) is not int or not low <= raw <= high:
        raise InputError(f"fuzz {label} must be an integer in [{low}, {high}]")
    return raw


def parse_fuzz_model(raw: Any) -> FuzzModel:
    if not isinstance(raw, dict) or not {"source", "sha256", "language"} <= raw.keys() <= _FIELDS:
        raise InputError("fuzz model requires source, sha256 and language, with optional engine, seed, time_budget and max_len")
    language = raw["language"]
    if not isinstance(language, str) or language not in LANGUAGES:
        raise InputError("fuzz language must be one of c, cpp, rust or python")
    source, digest = raw["source"], raw["sha256"]
    if (
        not isinstance(source, str) or len(source) > 240 or _PATH.fullmatch(source) is None
        or not source.endswith(_SUFFIX[language])
    ):
        raise InputError(f"fuzz source must be a portable relative {' or '.join(_SUFFIX[language])} path below the configuration")
    if any(part.endswith(".") or PureWindowsPath(part).is_reserved() for part in source.split("/")):
        raise InputError("fuzz source path contains a platform-reserved component")
    if not isinstance(digest, str) or _SHA256.fullmatch(digest) is None:
        raise InputError("fuzz sha256 must be a 64-digit lowercase SHA-256 of the reviewed harness source")
    engine = raw.get("engine", "auto")
    if not isinstance(engine, str) or engine not in ENGINES:
        raise InputError("fuzz engine must be one of auto, builtin, libfuzzer, afl or cargo-fuzz")
    if language not in _ENGINE_LANGUAGES[engine]:
        raise InputError(f"fuzz engine {engine} does not support {language} harnesses")
    return FuzzModel(
        source, digest, language, engine,
        _integer(raw.get("seed", DEFAULT_SEED), "seed", 0, MAX_SEED),
        _integer(raw.get("time_budget", DEFAULT_TIME_BUDGET), "time_budget", 1, MAX_TIME_BUDGET),
        _integer(raw.get("max_len", DEFAULT_MAX_LEN), "max_len", 1, MAX_INPUT_BYTES),
    )
