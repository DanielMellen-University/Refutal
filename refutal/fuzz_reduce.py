"""Minimize a crashing input with the engine's minimizer or delta debugging."""

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from .fuzz_build import BuiltHarness
from .fuzz_commands import afl_minimize, cargo_fuzz_minimize, libfuzzer_minimize
from .fuzz_exec import run_attempt
from .fuzz_minimize import delta_minimize
from .fuzz_tools import FuzzTools

ReplayCheck = Callable[[bytes], bool]


@dataclass(frozen=True)
class Minimized:
    data: bytes
    method: str
    command: tuple[str, ...] | None


def _engine_minimize(
    job: Path, built: BuiltHarness, tools: FuzzTools, env: Mapping[str, str], crash: bytes, time_budget: int,
) -> tuple[bytes | None, tuple[str, ...] | None, str]:
    original = job / "minimize-input"
    original.write_bytes(crash)
    output = job / "minimize-output"
    if output.exists():
        output.unlink()
    if built.engine == "libfuzzer":
        command = libfuzzer_minimize(built.binary, original.name, output.name, time_budget)
        run_attempt(command, job, env, max(time_budget, 10) + 60)
        method = "libfuzzer -minimize_crash=1"
    elif built.engine == "afl" and tools.minimizer is not None:
        command = afl_minimize(tools.minimizer, built.binary, original.name, output.name)
        run_attempt(command, job, env, 120)
        method = "afl-tmin"
    elif built.engine == "cargo-fuzz":
        command = cargo_fuzz_minimize(tools.fuzzer, original.name)
        run_attempt(command, job, env, 240)
        method = "cargo-fuzz tmin"
        candidates = sorted((job / "fuzz" / "artifacts" / "harness").glob("minimized-*"))
        output = candidates[-1] if candidates else output
    else:
        return None, None, "delta"
    if output.is_file() and not output.is_symlink():
        return output.read_bytes(), command, method
    return None, command, method


def minimize_crash(
    job: Path, built: BuiltHarness, tools: FuzzTools, env: Mapping[str, str], crash: bytes,
    still_fails: ReplayCheck, time_budget: int,
) -> Minimized:
    data, command, method = (None, None, "delta")
    if built.engine in ("libfuzzer", "afl", "cargo-fuzz"):
        data, command, method = _engine_minimize(job, built, tools, env, crash, time_budget)
    if data is not None and len(data) <= len(crash) and (data == crash or still_fails(data)):
        smaller, _ = delta_minimize(data, still_fails) if len(data) > 1 and built.engine != "libfuzzer" else (data, 0)
        if len(smaller) < len(data):
            return Minimized(smaller, method + " + delta", command)
        return Minimized(data, method, command)
    reduced, _ = delta_minimize(crash, still_fails)
    return Minimized(reduced, "delta", None)
