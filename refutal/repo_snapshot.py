"""Bounded, read-only inventory for explicitly selected source trees."""

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path, PureWindowsPath
import stat
from typing import BinaryIO, Iterator

from .jsonio import InputError
from .repo_paths import checked_mode, contained_path, safe_parts

MAX_ENTRIES = 24_000
MAX_LEVELS = 48
MAX_SOURCE_BYTES = 256 * 1024 * 1024
MAX_FILE_BYTES = 64 * 1024 * 1024
_GENERATED = frozenset(("build", "target", "node_modules", "__pycache__"))
_PRIVATE_SUFFIXES = frozenset((".key", ".p12", ".pfx", ".pem", ".kdbx"))


@dataclass(frozen=True)
class Entry:
    relative: str
    info: os.stat_result

    @property
    def directory(self) -> bool:
        return stat.S_ISDIR(self.info.st_mode)


def inventory(root: Path) -> tuple[Entry, ...]:
    contents = []
    seen = set()
    total = 0
    inspected = 0
    pending = [()]
    try:
        while pending:
            prefix = pending.pop()
            directory = root.joinpath(*prefix)
            if not stat.S_ISDIR(checked_mode(directory)):
                raise InputError("source directory changed during inventory")
            with os.scandir(directory) as scan:
                for item in scan:
                    inspected += 1
                    if inspected > MAX_ENTRIES:
                        raise InputError("source exceeds the inventory entry limit")
                    name = item.name
                    folded = name.casefold()
                    if name.startswith(".") or folded in _GENERATED or Path(folded).suffix in _PRIVATE_SUFFIXES:
                        continue
                    parts = (*prefix, name)
                    relative = "/".join(parts)
                    safe_parts(relative)
                    if PureWindowsPath(name).is_reserved():
                        raise InputError(f"reserved source path {relative!r}")
                    key = relative.casefold()
                    if key in seen:
                        raise InputError(f"source has a case-folding path collision at {relative!r}")
                    seen.add(key)
                    at = Path(item.path)
                    mode = checked_mode(at)
                    info = at.lstat()
                    if mode != info.st_mode:
                        raise InputError(f"source entry changed during inventory: {relative!r}")
                    if stat.S_ISDIR(mode):
                        if len(parts) > MAX_LEVELS:
                            raise InputError("source exceeds the directory depth limit")
                        pending.append(parts)
                    elif stat.S_ISREG(mode) and info.st_nlink == 1:
                        total += info.st_size
                        if info.st_size > MAX_FILE_BYTES or total > MAX_SOURCE_BYTES:
                            raise InputError("source exceeds the snapshot byte limit")
                    else:
                        raise InputError(f"expected a regular unlinked source file: {relative!r}")
                    contents.append(Entry(relative, info))
    except OSError as exc:
        raise InputError(f"source inventory failed: {exc.strerror or type(exc).__name__}") from exc
    return tuple(sorted(contents, key=lambda entry: entry.relative))


def _identity(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_mode, info.st_nlink)


@contextmanager
def read_entry(root: Path, entry: Entry) -> Iterator[BinaryIO]:
    """Open a known regular file only if it still matches the inventory."""
    if entry.directory:
        raise InputError("cannot read a source directory as a file")
    try:
        location = contained_path(root, entry.relative)
        if _identity(location.lstat()) != _identity(entry.info):
            raise InputError(f"source changed during snapshot: {entry.relative!r}")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(location, flags), "rb") as source:
            if _identity(os.fstat(source.fileno())) != _identity(entry.info):
                raise InputError(f"source changed during open: {entry.relative!r}")
            yield source
            if _identity(os.fstat(source.fileno())) != _identity(entry.info):
                raise InputError(f"source changed during read: {entry.relative!r}")
    except OSError as exc:
        raise InputError(f"source read failed for {entry.relative!r}: {exc.strerror or type(exc).__name__}") from exc
