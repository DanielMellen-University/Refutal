"""Discover only an already-complete, supported Linux Kani release."""

from dataclasses import dataclass
import os
from pathlib import Path
import re
import sys
from typing import Mapping

from .kani_options import KANI_VERSION

MISSING_KANI = (
    f"missing preinstalled Linux Kani {KANI_VERSION} release; set up the matching release separately "
    "(https://model-checking.github.io/kani/install-guide.html)"
)
_TOOLCHAIN_NAME = re.compile(r"[A-Za-z0-9_.-]{1,120}", re.ASCII)


@dataclass(frozen=True)
class InstalledKani:
    release: Path
    cargo: Path
    driver: Path
    toolchain_name: str


def find_kani(config_root: Path, inherited: Mapping[str, str], *, platform: str | None = None) -> InstalledKani | None:
    # The installed release layout and direct driver dispatch are supported on Linux only.
    if (platform or sys.platform) != "linux":
        return None
    try:
        base = Path(inherited["KANI_HOME"]) if inherited.get("KANI_HOME") else Path.home() / ".kani"
        if not base.is_absolute():
            return None
        release = (base / f"kani-{KANI_VERSION}").resolve(strict=True)
        if not release.is_dir() or release.is_relative_to(config_root):
            return None
        toolchain_file = release / "rust-toolchain-version"
        if not toolchain_file.is_file() or toolchain_file.stat().st_size > 128:
            return None
        with toolchain_file.open("rb") as marker:
            toolchain = marker.read(129).decode("ascii").strip()
        if _TOOLCHAIN_NAME.fullmatch(toolchain) is None:
            return None

        cargo = release / "toolchain/bin/cargo"
        driver = release / "bin/kani-driver"
        for tool in (cargo, driver, release / "bin/kani-compiler", release / "bin/cbmc", release / "toolchain/bin/rustc"):
            if (
                not tool.is_file() or not os.access(tool, os.X_OK)
                or tool.resolve(strict=True).is_relative_to(config_root)
            ):
                return None
        if not (release / "library/kani/kani_lib.c").is_file():
            return None
        # Keep driver under the real release bin directory. Cargo's toolchain may be a setup-created link.
        if driver.resolve(strict=True).parent != release / "bin":
            return None
        return InstalledKani(release, cargo, driver, toolchain)
    except (OSError, RuntimeError, ValueError):
        return None
