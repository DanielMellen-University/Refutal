"""Run one opted-in fuzz check and keep the first failing input as a counterexample."""

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Mapping

from .fuzz_build import BuiltHarness, LibFuzzerUnavailable, build_harness, prepare_environment
from .fuzz_builtin import run_builtin
from .fuzz_commands import cargo_fuzz_replay, libfuzzer_replay
from .fuzz_exec import Attempt, run_attempt
from .fuzz_external import run_external
from .fuzz_model import FuzzModel
from .fuzz_reduce import minimize_crash
from .fuzz_source import read_pinned_harness
from .fuzz_tools import FuzzTools, select_tools
from .fuzz_witness import FuzzCounterexample, build_fuzz_witness
from .jsonio import InputError
from .repo_process import job_base
from .runner import Result, Violation


@dataclass(frozen=True)
class FuzzRecord:
    result: Result
    witness: dict | None
    engine: str | None
    program: str | None


def replay_input(job: Path, built: BuiltHarness, tools: FuzzTools, env: Mapping[str, str], data: bytes) -> Attempt:
    """Execute one stored input with the built harness."""
    path = job / "replay.bin"
    path.write_bytes(data)
    if built.engine == "libfuzzer":
        return run_attempt(libfuzzer_replay(built.binary, path.name), job, env, 30)
    if built.engine == "cargo-fuzz":
        return run_attempt(cargo_fuzz_replay(tools.fuzzer, path.name), job, env, 240)
    return execute_input_named(job, built, env, path.name)


def execute_input_named(job: Path, built: BuiltHarness, env: Mapping[str, str], name: str) -> Attempt:
    return run_attempt((*built.program, name), job, env)


def _program_label(tools: FuzzTools, engine: str) -> str:
    tool = tools.compiler or tools.fuzzer or tools.python
    return f"{engine} ({tool.name})" if tool is not None else engine


def run_fuzz(
    config: Path, name: str, model: FuzzModel, inherited: Mapping[str, str], *, collect_witness: bool,
) -> FuzzRecord:
    try:
        source = read_pinned_harness(config, model)
        root = config.absolute().parent.resolve(strict=True)
        tools = select_tools(model, root, inherited)
        if tools.missing is not None:
            return FuzzRecord(Result(name, "skip", reason=tools.missing), None, None, None)
        with TemporaryDirectory(prefix="refutal-fuzz-", dir=job_base(root, inherited)) as directory:
            job = Path(directory).resolve()
            env = prepare_environment(job, root, inherited)
            built = build_harness(job, model, source, tools, env)
            if built.engine == "builtin":
                outcome = run_builtin(job, built, env, source, model.seed, model.time_budget, model.max_len)
                if outcome.error is not None:
                    raise InputError(outcome.error)
                crash = outcome.crash.data if outcome.crash is not None else None
                failure = outcome.crash.attempt if outcome.crash is not None else None
                executions = outcome.executions
                command = (*built.program, "input.bin")
            else:
                external = run_external(job, built, tools, model, env)
                if external.error is not None:
                    raise InputError(external.error)
                crash = min(external.crashes, key=len) if external.crashes else None
                failure = None
                executions = 0
                command = external.command
            label = _program_label(tools, built.engine)
            if crash is None:
                reason = (
                    f"no crash found by {built.engine} within {model.time_budget}s "
                    f"(seed {model.seed}); absence of a crash is not a proof"
                )
                return FuzzRecord(Result(name, "pass", executions, reason=reason), None, built.engine, label)
            if failure is None:
                failure = replay_input(job, built, tools, env, crash)
                if not failure.crashed:
                    raise InputError(f"{built.engine} wrote a crash artifact that does not fail on replay")

            def still_fails(candidate: bytes) -> bool:
                return replay_input(job, built, tools, env, candidate).crashed

            minimized = minimize_crash(job, built, tools, env, crash, still_fails, model.time_budget)
            confirmed = replay_input(job, built, tools, env, minimized.data)
            if not confirmed.crashed:
                minimized_data, minimizer = crash, "none"
                confirmed = failure
            else:
                minimized_data, minimizer = minimized.data, minimized.method
            kind = confirmed.failure_kind()
            detail = f"{built.engine} crash reproduced on replay: {kind}"
            result = Result(name, "fail", max(executions, 1), Violation(0, "crash", detail), None)
            witness = None
            if collect_witness:
                witness = build_fuzz_witness(FuzzCounterexample(
                    name, model, built.engine, source, minimized_data, crash, minimizer, kind,
                    tuple(command), executions,
                ))
            return FuzzRecord(result, witness, built.engine, label)
    except LibFuzzerUnavailable as exc:
        return FuzzRecord(Result(name, "skip", reason=str(exc)), None, None, None)
    except (InputError, OSError) as exc:
        detail = str(exc) if isinstance(exc, InputError) else exc.strerror or type(exc).__name__
        return FuzzRecord(Result(name, "error", reason=detail), None, None, None)
