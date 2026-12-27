"""Replay a stored fuzz counterexample by rebuilding the harness and rerunning the input."""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import os

from .fuzz_build import build_harness, prepare_environment
from .fuzz_run import replay_input
from .fuzz_tools import select_tools
from .fuzz_witness import parse_fuzz_witness
from .jsonio import InputError
from .repo_process import job_base
from .runner import Result, Violation


def replay_fuzz(raw: Any, inherited: dict[str, str] | None = None) -> Result:
    found, _ = parse_fuzz_witness(raw)
    inherited = os.environ if inherited is None else inherited
    root = Path.cwd().resolve()
    tools = select_tools(found.model, root, inherited)
    if tools.missing is not None:
        raise InputError(f"cannot replay fuzz counterexample: {tools.missing}")
    if tools.engine != found.engine:
        raise InputError("cannot replay fuzz counterexample: selected engine differs from the stored engine")
    try:
        with TemporaryDirectory(prefix="refutal-fuzz-replay-", dir=job_base(root, inherited)) as directory:
            job = Path(directory).resolve()
            env = prepare_environment(job, root, inherited)
            built = build_harness(job, found.model, found.source, tools, env)
            attempt = replay_input(job, built, tools, env, found.data)
    except OSError as exc:
        raise InputError(f"could not replay fuzz counterexample: {exc.strerror or type(exc).__name__}") from exc
    if attempt.start_error is not None:
        raise InputError(f"could not replay fuzz counterexample: {attempt.start_error}")
    if attempt.timed_out:
        raise InputError("fuzz counterexample replay timed out")
    if not attempt.crashed:
        raise InputError("fuzz counterexample input no longer reproduces the recorded failure")
    kind = attempt.failure_kind()
    if kind != found.failure:
        raise InputError(f"fuzz counterexample replay failed differently: {kind}, recorded {found.failure}")
    detail = f"{found.engine} crash reproduced on replay: {kind}"
    return Result(found.case, "fail", 1, Violation(0, "crash", detail))
