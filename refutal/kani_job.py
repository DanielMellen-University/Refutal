"""Create a no-dependency Cargo job without using the target's Cargo configuration."""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Mapping

from .jsonio import InputError
from .kani_install import InstalledKani
from .kani_options import CRATE_NAME
from .repo_process import build_environment, external_search_path

_MANIFEST = f"""[package]
name = "{CRATE_NAME}"
version = "0.0.0"
edition = "2021"
build = false
autobins = false
autoexamples = false
autotests = false
autobenches = false

[lib]
path = "src/lib.rs"

[workspace]
"""


@dataclass(frozen=True)
class KaniJob:
    path: Path
    env: dict[str, str]


def prepare_job(job: Path, source: str, installation: InstalledKani, config_root: Path,
                inherited: Mapping[str, str]) -> KaniJob:
    for ancestor in job.parents:
        if any(os.path.lexists(ancestor / ".cargo" / name) for name in ("config.toml", "config")):
            raise InputError("Kani scratch would inherit an external Cargo configuration")
    source_dir = job / "src"
    source_dir.mkdir()
    (source_dir / "lib.rs").write_bytes(source.encode("utf-8"))
    (job / "Cargo.toml").write_text(_MANIFEST, encoding="utf-8")
    subcommands = job / "subcommands"
    subcommands.mkdir()
    # Cargo dispatches "kani" with argv[1] == "kani" to the release's real
    # driver. The normal cargo-kani proxy is never placed first or executed.
    (subcommands / "cargo-kani").symlink_to(installation.driver)
    search = external_search_path(inherited.get("PATH", ""), config_root)
    runtime_bins = (subcommands, installation.release / "bin", installation.release / "toolchain/bin")
    path = os.pathsep.join((*map(str, runtime_bins), *((search,) if search else ())))
    env = build_environment(job, path, inherited)
    env.pop("RUSTUP_HOME", None)
    env.update(
        CARGO_NET_OFFLINE="true",
        CARGO_BUILD_RUSTC_WRAPPER="",
        CARGO_BUILD_RUSTC_WORKSPACE_WRAPPER="",
        RUSTUP_TOOLCHAIN=installation.toolchain_name,
        PYTHONPATH=str(installation.release / "pyroot"),
    )
    return KaniJob(job, env)
