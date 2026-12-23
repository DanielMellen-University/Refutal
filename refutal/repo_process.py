"""Process settings for opt-in builds of reviewed local source."""

import os
from pathlib import Path
from typing import Mapping

# Keep only operating-system/toolchain discovery, never inheriting general
# application tokens or target-specific runtime environment variables.
_SYSTEM_KEYS = (
    "SystemRoot", "SYSTEMROOT", "WINDIR", "PATHEXT", "INCLUDE", "LIB", "LIBPATH",
    "VCToolsInstallDir", "WindowsSdkDir", "RUSTUP_HOME",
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
