"""Run an approved, local TLC check and retain only normalized evidence."""

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from .jsonio import InputError
from .runner import Result, Violation
from .tlc_frames import TlcFrame, parse_frames
from .tlc_install import MISSING_TLC, find_tlc
from .tlc_lex import check_standalone
from .tlc_model import TlcModel
from .tlc_process import invoke_tlc
from .tlc_source import read_tlc_source
from .tlc_verdict import TlcFailure, classify_tlc


@dataclass(frozen=True)
class TlcRecord:
    result: Result
    failure: TlcFailure | None = None
    jar_sha256: str | None = None
    program: str | None = None


def _version(frames: tuple[TlcFrame, ...]) -> str:
    banners = [frame.body for frame in frames if frame.code == 2262 and frame.severity == 0]
    if len(banners) != 1 or not banners[0].startswith("TLC2 ") or not 6 <= len(banners[0]) <= 160:
        raise InputError("TLC did not report one supported tool-mode version banner")
    if any(ord(char) < 32 or ord(char) > 126 for char in banners[0]):
        raise InputError("TLC version banner must be plain text")
    return banners[0]


def run_tlc(config: Path, case: str, model: TlcModel, inherited: Mapping[str, str]) -> TlcRecord:
    try:
        root = config.absolute().parent.resolve(strict=True)
        installed = find_tlc(root, inherited)
        if installed is None:
            return TlcRecord(Result(case, "skip", reason=MISSING_TLC))
        source = read_tlc_source(root, model)
        check_standalone(model, source)
        process = invoke_tlc(root, model, source, installed, inherited)
        if process.message == "command timed out":
            return TlcRecord(Result(case, "skip", reason="TLC reached its invocation timeout; no proof"))
        if process.message is not None:
            raise InputError(process.message)
        frames = parse_frames(process.output)
        version = _version(frames)
        verdict = classify_tlc(frames, process.exit_code)
        failure = verdict.failure
        if failure is None:
            result = Result(case, "pass", reason=f"TLC exhausted the configured model ({verdict.explored} distinct states)")
        else:
            size = len(failure.trace.states)
            detail = f"TLC reported a {failure.kind} counterexample in the configured model"
            result = Result(case, "fail", size, Violation(size - 1, failure.property, detail))
        return TlcRecord(result, failure, installed.jar_sha256, version)
    except (InputError, OSError, RuntimeError) as exc:
        message = (exc.strerror or type(exc).__name__) if isinstance(exc, OSError) else str(exc)
        return TlcRecord(Result(case, "error", reason=message))
