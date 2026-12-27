"""Prepare a disposable job directory and build the reviewed harness."""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Mapping

from .fuzz_commands import (
    EXE, afl_build, binary_name, builtin_build, cargo_fuzz_project, libfuzzer_build,
)
from .fuzz_exec import run_attempt
from .fuzz_model import FuzzModel
from .fuzz_tools import FuzzTools
from .jsonio import InputError
from .repo_process import build_environment, external_search_path

BUILD_TIMEOUT = 120.0
_SOURCE_NAMES = {"c": "harness.c", "cpp": "harness.cpp", "rust": "harness.rs", "python": "harness.py"}


class LibFuzzerUnavailable(InputError):
    """The compiler exists but cannot produce a working libFuzzer binary here."""


@dataclass(frozen=True)
class BuiltHarness:
    """How to execute one input: a program prefix plus the input path argument."""

    engine: str
    program: tuple[str, ...]
    binary: Path | None
    build_command: tuple[str, ...] | None


def prepare_environment(job: Path, root: Path, inherited: Mapping[str, str]) -> dict[str, str]:
    env = build_environment(job, external_search_path(inherited.get("PATH", ""), root), inherited)
    env["AFL_SKIP_CPUFREQ"] = "1"
    env["AFL_NO_UI"] = "1"
    env["AFL_BENCH_UNTIL_CRASH"] = "1"
    env["ASAN_OPTIONS"] = "abort_on_error=1:detect_leaks=0"
    return env


def _build(argv: tuple[str, ...], job: Path, env: Mapping[str, str], output: Path) -> None:
    result = run_attempt(argv, job, env, BUILD_TIMEOUT)
    if result.start_error or result.timed_out or result.exit_code != 0 or not output.is_file():
        detail = result.start_error or ("build timed out" if result.timed_out else result.output.strip()[-600:])
        raise InputError(f"fuzz harness build failed: {detail}")


def build_harness(job: Path, model: FuzzModel, source: bytes, tools: FuzzTools, env: Mapping[str, str]) -> BuiltHarness:
    engine = tools.engine
    if engine == "cargo-fuzz":
        for relative, data in cargo_fuzz_project(source).items():
            path = job / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (job / "artifacts").mkdir(exist_ok=True)
        return BuiltHarness(engine, (str(tools.fuzzer),), None, None)
    name = _SOURCE_NAMES[model.language]
    (job / name).write_bytes(source)
    if engine == "builtin" and model.language == "python":
        return BuiltHarness(engine, (str(tools.python), name), None, None)
    if engine == "libfuzzer":
        output = job / binary_name("fuzz")
        command = libfuzzer_build(tools.compiler, name, output.name)
    elif engine == "afl":
        output = job / binary_name("target")
        command = afl_build(tools.compiler, name, output.name)
    else:
        output = job / binary_name("target")
        command = builtin_build(tools.compiler, model.language, name, output.name)
    _build(command, job, env, output)
    if engine == "libfuzzer" and os.name == "nt":
        probe = run_attempt((str(output), "-help=1"), job, env, 30.0)
        if probe.exit_code != 0:
            raise LibFuzzerUnavailable(
                "clang is installed but its libFuzzer runtime did not start on this Windows host"
            )
    if engine == "libfuzzer":
        return BuiltHarness(engine, (str(output),), output, command)
    return BuiltHarness(engine, (str(output),), output, command)


def executable_suffix() -> str:
    return EXE
