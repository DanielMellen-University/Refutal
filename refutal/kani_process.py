"""Run one trusted Kani harness with bounded time and verified machine output."""

from dataclasses import dataclass
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from typing import Mapping

from .jsonio import InputError, decode_json
from .kani_install import InstalledKani
from .kani_job import prepare_job
from .kani_options import EXPORT_NAME, KaniOptions
from .repo_paths import checked_mode, contained_path
from .repo_process import ProcessResult, execute, job_base
from .repo_snapshot import Entry, read_entry

MAX_EXPORT_BYTES = 512 * 1024


@dataclass(frozen=True)
class KaniCapture:
    process: ProcessResult
    export: object


def read_export(job: Path) -> object:
    try:
        path = contained_path(job, EXPORT_NAME)
        mode = checked_mode(path)
        info = path.lstat()
        if not stat.S_ISREG(mode) or info.st_nlink != 1:
            raise InputError("Kani export must be a regular unlinked result")
        if info.st_size > MAX_EXPORT_BYTES:
            raise InputError("Kani export exceeds the result byte limit")
        with read_entry(job, Entry(EXPORT_NAME, info)) as handle:
            data = handle.read(MAX_EXPORT_BYTES + 1)
    except FileNotFoundError as exc:
        raise InputError("Kani did not write the required verification export") from exc
    if len(data) > MAX_EXPORT_BYTES:
        raise InputError("Kani export exceeds the result byte limit")
    try:
        return decode_json(data)
    except (ValueError, RecursionError) as exc:
        raise InputError("Kani export is not a complete valid JSON result") from exc


def invoke_kani(
    root: Path, source: str, name: str, options: KaniOptions, installation: InstalledKani, inherited: Mapping[str, str],
) -> KaniCapture:
    with TemporaryDirectory(prefix="refutal-kani-", dir=job_base(root, inherited)) as directory:
        job = prepare_job(Path(directory).resolve(), source, installation, root, inherited)
        process = execute((str(installation.cargo), *options.argv(name)), job.path, job.env, options.timeout)
        if process.message is not None or process.exit_code not in (0, 1):
            return KaniCapture(process, None)
        return KaniCapture(process, read_export(job.path))
