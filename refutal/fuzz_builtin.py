"""Built-in structured fuzz runner: seeded inputs fed to a harness as a file."""

from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Mapping

from .fuzz_build import BuiltHarness
from .fuzz_exec import Attempt, run_attempt
from .fuzz_generate import InputGenerator, source_tokens

MAX_EXECUTIONS = 20000
INPUT_NAME = "input.bin"


@dataclass(frozen=True)
class FoundCrash:
    data: bytes
    attempt: Attempt
    executions: int


@dataclass(frozen=True)
class BuiltinOutcome:
    crash: FoundCrash | None
    executions: int
    error: str | None = None


def execute_input(job: Path, built: BuiltHarness, env: Mapping[str, str], data: bytes) -> Attempt:
    (job / INPUT_NAME).write_bytes(data)
    return run_attempt((*built.program, INPUT_NAME), job, env)


def run_builtin(
    job: Path, built: BuiltHarness, env: Mapping[str, str], source: bytes, seed: int, time_budget: int, max_len: int,
) -> BuiltinOutcome:
    generator = InputGenerator(seed, max_len, source_tokens(source))
    deadline = monotonic() + time_budget
    executions = 0
    while executions < MAX_EXECUTIONS and monotonic() < deadline:
        data = generator.next()
        attempt = execute_input(job, built, env, data)
        executions += 1
        if attempt.start_error is not None:
            return BuiltinOutcome(None, executions, attempt.start_error)
        if attempt.crashed:
            return BuiltinOutcome(FoundCrash(data, attempt, executions), executions)
        if not attempt.timed_out and executions <= 512:
            generator.remember(data)
    return BuiltinOutcome(None, executions)
