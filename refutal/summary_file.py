"""Append advisory Markdown only to an explicitly selected regular file."""

from contextlib import contextmanager
from collections.abc import Iterable
import os
from pathlib import Path
import stat
from typing import BinaryIO

from .jsonio import InputError

MAX_STEP_SUMMARY_BYTES = 1024 * 1024


def _regular(info: os.stat_result) -> bool:
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return stat.S_ISREG(info.st_mode) and not (getattr(info, "st_file_attributes", 0) & reparse)


@contextmanager
def open_summary(path: Path, *, protected: Iterable[Path] = ()):
    """Open an existing caller-selected summary, with no create or truncate."""
    if not path.is_absolute():
        raise InputError("an absolute GitHub summary file path is required")
    before = path.lstat()
    if not _regular(before):
        raise InputError("GitHub summary must be an existing regular file, not a link")
    flags = os.O_WRONLY | os.O_APPEND
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags)
    try:
        with os.fdopen(descriptor, "ab", buffering=0, closefd=False) as stream:
            opened = os.fstat(stream.fileno())
            if not _regular(opened) or not os.path.samestat(opened, before):
                raise InputError("GitHub summary file changed while opening")
            for entry in protected:
                try:
                    same_file = os.path.samestat(opened, entry.stat())
                except FileNotFoundError:
                    continue
                if same_file:
                    raise InputError("GitHub summary aliases a configured input or result file")
            yield stream
    finally:
        os.close(descriptor)


def append_summary(stream: BinaryIO, text: str) -> None:
    """Respect the runner's per-step summary cap without replacing output."""
    payload = ("\n\n" + text + "\n").encode("utf-8")
    current = os.fstat(stream.fileno()).st_size
    if current + len(payload) > MAX_STEP_SUMMARY_BYTES:
        raise InputError("GitHub step summary would exceed the 1 MiB limit")
    if stream.write(payload) != len(payload):
        raise OSError("GitHub step summary was only partially written")
