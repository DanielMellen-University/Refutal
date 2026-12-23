"""Discover only already installed Java and one explicitly pinned local TLC jar."""

from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import stat
from typing import Mapping

from .jsonio import InputError
from .repo_paths import checked_mode, contained_path
from .repo_process import external_search_path
from .repo_snapshot import Entry, read_entry
from .tlc_model import sha256_pin

MAX_JAR_BYTES = 16 * 1024 * 1024
JAR_PATH = "REFUTAL_TLC_JAR"
JAR_PIN = "REFUTAL_TLC_JAR_SHA256"
MISSING_TLC = f"TLC unavailable: install Java and explicitly configure {JAR_PATH} and {JAR_PIN}"


@dataclass(frozen=True)
class InstalledTlc:
    java: Path
    jar: bytes
    jar_sha256: str


def _read_jar(selected: Path, digest: str) -> bytes | None:
    if not selected.is_absolute() or selected.suffix.lower() != ".jar":
        raise InputError(f"{JAR_PATH} must be an absolute local .jar path")
    try:
        directory = selected.parent.resolve(strict=True)
        jar = contained_path(directory, selected.name)
        mode = checked_mode(jar)
        info = jar.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode) or info.st_nlink != 1:
        raise InputError("TLC jar must be a regular, unlinked file")
    if info.st_size > MAX_JAR_BYTES:
        raise InputError("TLC jar exceeds the input size limit")
    with read_entry(directory, Entry(selected.name, info)) as stream:
        data = stream.read(MAX_JAR_BYTES + 1)
    if len(data) > MAX_JAR_BYTES:
        raise InputError("TLC jar exceeds the input size limit")
    if not data.startswith(b"PK\x03\x04") or sha256(data).hexdigest() != digest:
        raise InputError("TLC jar does not match its reviewed SHA-256 or is not a jar")
    return data


def _find_java(search_path: str, root: Path) -> Path | None:
    # shutil.which can insert the current directory on Windows 3.11 and
    # can honor PATHEXT script extensions. Accept a native binary only from
    # the selected absolute PATH directories, not a model-local executable.
    filename = "java.exe" if os.name == "nt" else "java"
    for entry in filter(None, search_path.split(os.pathsep)):
        path = Path(entry) / filename
        try:
            selected = path.resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        if selected.is_relative_to(root):
            raise InputError("TLC requires an installed Java executable outside the model directory")
        if selected.is_file() and os.access(selected, os.X_OK):
            return selected
    return None


def find_tlc(root: Path, inherited: Mapping[str, str]) -> InstalledTlc | None:
    path, raw_digest = inherited.get(JAR_PATH), inherited.get(JAR_PIN)
    if not path and not raw_digest:
        return None
    if not path or not raw_digest:
        raise InputError(f"set both {JAR_PATH} and {JAR_PIN}, or neither")
    digest = sha256_pin(raw_digest, JAR_PIN)
    search_path = external_search_path(inherited.get("PATH", ""), root)
    java = _find_java(search_path, root)
    if java is None:
        return None
    data = _read_jar(Path(path), digest)
    if data is None:
        return None
    return InstalledTlc(java, data, digest)
