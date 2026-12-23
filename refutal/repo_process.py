"""Process settings for opt-in builds of reviewed local source."""

from dataclasses import dataclass
import os
from pathlib import Path
import signal
import subprocess
from threading import Event, Thread
from time import monotonic
from typing import Mapping

from .jsonio import InputError

# Keep only operating-system/toolchain discovery, never inheriting general
# application tokens or target-specific runtime environment variables.
_SYSTEM_KEYS = (
    "SystemRoot", "SYSTEMROOT", "SystemDrive", "WINDIR", "COMSPEC", "PATHEXT",
    "ProgramData", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432",
    "INCLUDE", "LIB", "LIBPATH", "VCToolsInstallDir", "WindowsSdkDir", "RUSTUP_HOME",
)


def external_search_path(value: str, excluded: Path) -> str:
    """Keep only absolute tool directories outside the target's source tree."""
    result = {}
    for entry in value.split(os.pathsep):
        try:
            path = Path(entry)
            if path.is_absolute():
                real = path.resolve(strict=True)
                if real.is_dir() and not real.is_relative_to(excluded):
                    result[str(real)] = None
        except (OSError, RuntimeError):
            continue
    return os.pathsep.join(result)


def job_base(source: Path, inherited: Mapping[str, str]) -> Path:
    """Choose scratch outside the source without making a probe file there."""
    candidates = [inherited.get(key, "") for key in ("TMPDIR", "TEMP", "TMP")]
    if os.name == "nt":
        candidates.append(str(Path.home() / "AppData" / "Local" / "Temp"))
    else:
        candidates.extend(("/tmp", "/var/tmp"))
    for candidate in candidates:
        try:
            path = Path(candidate)
            if not path.is_absolute():
                continue
            actual = path.resolve(strict=True)
            if actual.is_dir() and not actual.is_relative_to(source) and os.access(actual, os.W_OK | os.X_OK):
                return actual
        except (OSError, RuntimeError):
            continue
    raise InputError("no writable disposable work directory exists outside the selected source")


def build_environment(work: Path, search_path: str, inherited: Mapping[str, str]) -> dict[str, str]:
    home, temp, cargo = (work / name for name in ("home", "tmp", "cargo-home"))
    for directory in (home, temp, cargo):
        directory.mkdir(exist_ok=True)
    env = {key: inherited[key] for key in _SYSTEM_KEYS if inherited.get(key)}
    # A rustup proxy can use an existing compiler toolchain without using
    # the original Cargo home or any of its registry credentials/config.
    if "RUSTUP_HOME" not in env:
        rustup = Path.home() / ".rustup"
        if rustup.is_dir():
            env["RUSTUP_HOME"] = str(rustup)
    env.update(
        PATH=search_path,
        HOME=str(home),
        USERPROFILE=str(home),
        TMP=str(temp),
        TEMP=str(temp),
        TMPDIR=str(temp),
        CARGO_HOME=str(cargo),
        CARGO_NET_OFFLINE="true",
        CMAKE_BUILD_PARALLEL_LEVEL="2",
        LC_ALL="C",
    )
    return env


MAX_OUTPUT_BYTES = 256 * 1024


@dataclass(frozen=True)
class ProcessResult:
    argv: tuple[str, ...]
    exit_code: int | None
    message: str | None
    output: str


def _stop(process: subprocess.Popen) -> None:
    if os.name == "posix":
        # A compiler or test may spawn children. Stop the isolated group.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif process.poll() is None:
        # Windows builders frequently need MSBuild descendants. The system
        # taskkill executable is not discovered in user/target PATH.
        system = os.environ.get("SystemRoot") or os.environ.get("SYSTEMROOT")
        if system and Path(system).is_absolute():
            taskkill = Path(system) / "System32" / "taskkill.exe"
            try:
                subprocess.run(
                    (str(taskkill), "/PID", str(process.pid), "/T", "/F"), stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
        if process.poll() is None:
            process.kill()


def execute(
    argv: tuple[str, ...], cwd: Path, env: Mapping[str, str], timeout: float,
) -> ProcessResult:
    """Run an exact argument vector without a shell or interactive input."""
    if not 0 < timeout <= 600:
        return ProcessResult(argv, None, "command timeout must be in (0, 600] seconds", "")
    if not argv or not Path(argv[0]).is_absolute():
        return ProcessResult(argv, None, "an absolute resolved tool is required", "")
    try:
        with subprocess.Popen(
            argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=(os.name == "posix"),
        ) as process:
            assert process.stdout is not None
            descriptor = process.stdout.fileno()
            data = bytearray()
            overflow, read_error, done = Event(), Event(), Event()

            def drain() -> None:
                try:
                    while block := os.read(descriptor, 8192):
                        remaining = MAX_OUTPUT_BYTES - len(data)
                        data.extend(block[:remaining])
                        if len(block) > remaining:
                            overflow.set()
                            return
                except OSError:
                    read_error.set()
                finally:
                    done.set()

            Thread(target=drain, daemon=True).start()
            stop_at = monotonic() + timeout
            message = None
            while process.poll() is None or not done.is_set():
                if overflow.is_set():
                    message = "command exceeded the output limit"
                    break
                if monotonic() >= stop_at:
                    message = "command timed out"
                    break
                if done.is_set():
                    try:
                        process.wait(timeout=0.05)
                    except subprocess.TimeoutExpired:
                        continue
                else:
                    done.wait(0.05)
            if overflow.is_set():
                message = "command exceeded the output limit"
            elif read_error.is_set() and message is None:
                message = "could not read command output"
            if message:
                _stop(process)
            exit_code = process.wait()
            done.wait(0.2)
            return ProcessResult(argv, exit_code, message, bytes(data).decode("utf-8", errors="replace"))
    except OSError as exc:
        return ProcessResult(argv, None, f"could not start command: {exc.strerror or type(exc).__name__}", "")
