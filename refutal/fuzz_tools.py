"""Locate preinstalled compilers and fuzzers without installing anything."""

from dataclasses import dataclass
import os
from pathlib import Path
import sys
from typing import Mapping

from .fuzz_model import FuzzModel
from .repo_process import external_search_path
from .repo_tools import ToolSpec, resolve_tool

COMPILERS = {
    "c": (("clang", "gcc", "cc"), ("cl",)),
    "cpp": (("clang++", "g++", "c++"), ("cl",)),
    "rust": (("rustc",), ("rustc",)),
}
LIBFUZZER = {"c": ("clang",), "cpp": ("clang++",)}
AFL_COMPILERS = {"c": ("afl-clang-fast", "afl-cc", "afl-gcc-fast", "afl-gcc"),
                 "cpp": ("afl-clang-fast++", "afl-c++", "afl-g++-fast", "afl-g++")}
HINT = "install it and put it on PATH; Refutal does not install tools"


@dataclass(frozen=True)
class FuzzTools:
    engine: str
    compiler: Path | None = None
    fuzzer: Path | None = None
    minimizer: Path | None = None
    python: Path | None = None
    missing: str | None = None


def find_tool(name: str, root: Path, search: str) -> Path | None:
    tool = resolve_tool(ToolSpec(name, HINT), search)
    if tool is None:
        return None
    try:
        return None if tool.resolve(strict=True).is_relative_to(root.resolve(strict=True)) else tool
    except (OSError, RuntimeError):
        return None


def _first(names: tuple[str, ...], root: Path, search: str) -> Path | None:
    for name in names:
        found = find_tool(name, root, search)
        if found is not None:
            return found
    return None


def _compiler(language: str, root: Path, search: str) -> Path | None:
    posix, windows = COMPILERS[language]
    return _first(windows if os.name == "nt" else posix, root, search)


def select_tools(model: FuzzModel, root: Path, inherited: Mapping[str, str]) -> FuzzTools:
    """Choose the requested engine, or for auto the best installed engine for the language."""
    search = external_search_path(inherited.get("PATH", ""), root)
    language = model.language
    engine = model.engine
    if engine == "auto":
        if language in LIBFUZZER and _first(LIBFUZZER[language], root, search) is not None:
            engine = "libfuzzer"
        elif language == "rust" and find_tool("cargo-fuzz", root, search) is not None:
            engine = "cargo-fuzz"
        else:
            engine = "builtin"
    if engine == "builtin":
        if language == "python":
            return FuzzTools(engine, python=Path(sys.executable).resolve())
        compiler = _compiler(language, root, search)
        if compiler is None:
            names = ", ".join(COMPILERS[language][1 if os.name == "nt" else 0])
            return FuzzTools(engine, missing=f"no {language} compiler found ({names}); {HINT}")
        return FuzzTools(engine, compiler=compiler)
    if engine == "libfuzzer":
        compiler = _first(LIBFUZZER[language], root, search)
        if compiler is None:
            return FuzzTools(engine, missing=f"missing tool {LIBFUZZER[language][0]!r} for libFuzzer; {HINT}")
        return FuzzTools(engine, compiler=compiler)
    if engine == "afl":
        fuzzer = find_tool("afl-fuzz", root, search)
        compiler = _first(AFL_COMPILERS[language], root, search)
        if fuzzer is None or compiler is None:
            return FuzzTools(engine, missing=f"missing AFL++ tools (afl-fuzz and an afl compiler); {HINT}")
        return FuzzTools(engine, compiler=compiler, fuzzer=fuzzer, minimizer=find_tool("afl-tmin", root, search))
    fuzzer = find_tool("cargo-fuzz", root, search)
    if fuzzer is None or find_tool("cargo", root, search) is None:
        return FuzzTools(engine, missing=f"missing tool 'cargo-fuzz' or 'cargo'; {HINT}")
    return FuzzTools(engine, fuzzer=fuzzer)
