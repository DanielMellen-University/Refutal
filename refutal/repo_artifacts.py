"""Collect only small, declared build artifacts from the disposable copy."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import stat

from .jsonio import InputError
from .repo_paths import checked_mode, contained_path
from .repo_snapshot import Entry, read_entry

MAX_ARTIFACT_BYTES = 128 * 1024


@dataclass(frozen=True)
class Artifact:
    path: str
    size: int
    sha256: str | None
    text: str | None
    note: str | None


def collect(work: Path, paths: tuple[str, ...]) -> tuple[Artifact, ...]:
    artifacts = []
    for name in paths:
        try:
            path = contained_path(work, name)
            info = path.lstat()
            if not stat.S_ISREG(checked_mode(path)) or info.st_nlink != 1:
                raise InputError("artifact is not a regular unlinked file")
            with read_entry(work, Entry(name, info)) as source:
                data = source.read(MAX_ARTIFACT_BYTES + 1)
            if len(data) > MAX_ARTIFACT_BYTES:
                artifacts.append(Artifact(name, info.st_size, None, None, "artifact exceeds collection limit"))
            else:
                artifacts.append(Artifact(name, len(data), hashlib.sha256(data).hexdigest(), data.decode(
                    "utf-8", errors="replace",
                ), None))
        except FileNotFoundError:
            continue
        except (OSError, InputError):
            artifacts.append(Artifact(name, 0, None, None, "artifact is not readable inside the build workspace"))
    return tuple(artifacts)
