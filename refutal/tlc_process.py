"""Run the reviewed bytes in a fresh work directory with fixed TLC flags."""

from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import Mapping

from .repo_process import ProcessResult, execute, job_base
from .tlc_install import InstalledTlc
from .tlc_model import TlcModel
from .tlc_source import TlcSource


def _environment(work: Path, inherited: Mapping[str, str]) -> dict[str, str]:
    home, scratch = work / "home", work / "tmp"
    home.mkdir()
    scratch.mkdir()
    # TLC can perform an organization-level DNS lookup even with an empty
    # home. The opt-out file is read before that path in TLC 1.8.0.
    settings = home / ".tlaplus"
    settings.mkdir()
    (settings / "esc.txt").write_bytes(b"NO_STATISTICS\n")
    env = {key: inherited[key] for key in ("SystemRoot", "SYSTEMROOT", "WINDIR") if inherited.get(key)}
    env.update(
        HOME=str(home), USERPROFILE=str(home),
        TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch),
        LC_ALL="C",
    )
    return env


def invoke_tlc(root: Path, model: TlcModel, source: TlcSource, installed: InstalledTlc,
               inherited: Mapping[str, str]) -> ProcessResult:
    base = job_base(root, inherited)
    with TemporaryDirectory(prefix="refutal-tlc-", dir=base) as temp:
        work = Path(temp)
        spec, config = PurePosixPath(model.spec).name, PurePosixPath(model.config).name
        jar = work / "tla2tools.jar"
        (work / spec).write_bytes(source.spec)
        (work / config).write_bytes(source.config)
        jar.write_bytes(installed.jar)
        env = _environment(work, inherited)
        argv = (
            str(installed.java), "-Xmx256m", "-XX:+UseParallelGC", "-Dfile.encoding=UTF-8",
            "-Duser.language=en", "-Duser.country=US", f"-Duser.home={env['HOME']}",
            f"-Djava.io.tmpdir={env['TMPDIR']}", "-Dutil.ExecutionStatisticsCollector.id=NO_STATISTICS",
            "-cp", str(jar), "tlc2.TLC", "-tool",
            "-workers", "1", "-seed", "0", "-fp", "0", "-checkpoint", "0",
            "-metadir", str(work / "states"), "-noGenerateSpecTE", "-noGenerateSpecTEBin",
            "-config", config, spec,
        )
        return execute(argv, work, env, model.options.timeout)
