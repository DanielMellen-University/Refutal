"""Drive libFuzzer, AFL++ and cargo-fuzz, then collect their crash artifacts."""

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .fuzz_build import BuiltHarness
from .fuzz_commands import afl_run, cargo_fuzz_run, libfuzzer_run
from .fuzz_exec import Attempt, run_attempt
from .fuzz_model import FuzzModel, MAX_INPUT_BYTES
from .fuzz_tools import FuzzTools

MAX_ARTIFACTS = 64


@dataclass(frozen=True)
class ExternalOutcome:
    crashes: tuple[bytes, ...]
    names: tuple[str, ...]
    attempt: Attempt
    command: tuple[str, ...]
    error: str | None = None


def _read_artifacts(paths: list[Path]) -> tuple[tuple[bytes, ...], tuple[str, ...]]:
    crashes, names = [], []
    for path in sorted(paths)[:MAX_ARTIFACTS]:
        if path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_INPUT_BYTES * 16:
            crashes.append(path.read_bytes())
            names.append(path.name)
    return tuple(crashes), tuple(names)


def _libfuzzer_artifacts(job: Path) -> list[Path]:
    folder = job / "artifacts"
    found = []
    for pattern in ("crash-*", "leak-*", "timeout-*", "oom-*"):
        found.extend(folder.glob(pattern))
    return found


def run_external(
    job: Path, built: BuiltHarness, tools: FuzzTools, model: FuzzModel, env: Mapping[str, str],
) -> ExternalOutcome:
    budget = model.time_budget
    grace = budget + 60
    if built.engine == "libfuzzer":
        (job / "artifacts").mkdir(exist_ok=True)
        (job / "corpus").mkdir(exist_ok=True)
        command = libfuzzer_run(built.binary, model.seed, budget, model.max_len, "artifacts", "corpus")
        attempt = run_attempt(command, job, env, grace)
        crashes, names = _read_artifacts(_libfuzzer_artifacts(job))
    elif built.engine == "afl":
        seeds = job / "seeds"
        seeds.mkdir(exist_ok=True)
        (seeds / "seed").write_bytes(b"seed")
        command = afl_run(tools.fuzzer, built.binary, model.seed, budget, "seeds", "afl-out")
        attempt = run_attempt(command, job, env, grace)
        folder = job / "afl-out" / "default" / "crashes"
        if not folder.is_dir():
            folder = job / "afl-out" / "crashes"
        crashes, names = _read_artifacts([p for p in folder.glob("id:*")] if folder.is_dir() else [])
    else:
        command = cargo_fuzz_run(tools.fuzzer, model.seed, budget, model.max_len)
        attempt = run_attempt(command, job, env, grace + 180)
        folder = job / "fuzz" / "artifacts" / "harness"
        crashes, names = _read_artifacts(list(folder.glob("crash-*")) if folder.is_dir() else [])
    error = None
    if attempt.start_error is not None:
        error = attempt.start_error
    elif not crashes and attempt.timed_out:
        error = f"{built.engine} did not finish within its time budget"
    elif not crashes and built.engine != "libfuzzer" and attempt.exit_code not in (0, None) and built.engine == "cargo-fuzz":
        error = f"cargo-fuzz exited with code {attempt.exit_code}: {attempt.output.strip()[-400:]}"
    elif not crashes and built.engine == "libfuzzer" and attempt.exit_code not in (0,):
        error = f"libFuzzer exited with code {attempt.exit_code} without writing a crash artifact"
    return ExternalOutcome(crashes, names, attempt, command, error)
