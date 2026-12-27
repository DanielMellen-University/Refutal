"""Run harness builds and executions inside a disposable job directory."""

from dataclasses import dataclass
import os
from pathlib import Path
import signal
import subprocess
from typing import Mapping

MAX_CAPTURE_BYTES = 64 * 1024
RUN_TIMEOUT = 10.0


@dataclass(frozen=True)
class Attempt:
    exit_code: int | None
    timed_out: bool
    output: str
    start_error: str | None = None

    @property
    def crashed(self) -> bool:
        if self.timed_out or self.start_error is not None or self.exit_code is None:
            return False
        return self.exit_code != 0

    def failure_kind(self) -> str:
        code = self.exit_code
        if code is None:
            return "error"
        if code < 0:
            try:
                return "signal " + signal.Signals(-code).name
            except ValueError:
                return f"signal {-code}"
        if os.name == "nt" and code >= 0xC0000000:
            return f"exception 0x{code:08x}"
        if "ERROR: AddressSanitizer" in self.output:
            return "sanitizer error"
        return f"exit code {code}"


def run_attempt(
    argv: tuple[str, ...], cwd: Path, env: Mapping[str, str], timeout: float = RUN_TIMEOUT,
    stdin_bytes: bytes | None = None,
) -> Attempt:
    if not argv or not Path(argv[0]).is_absolute():
        return Attempt(None, False, "", "an absolute resolved tool is required")
    try:
        completed = subprocess.run(
            argv, cwd=cwd, env=dict(env), input=stdin_bytes if stdin_bytes is not None else b"",
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = exc.output or b""
        return Attempt(None, True, output[-MAX_CAPTURE_BYTES:].decode("utf-8", errors="replace"))
    except OSError as exc:
        return Attempt(None, False, "", f"could not start command: {exc.strerror or type(exc).__name__}")
    return Attempt(completed.returncode, False, completed.stdout[-MAX_CAPTURE_BYTES:].decode("utf-8", errors="replace"))
