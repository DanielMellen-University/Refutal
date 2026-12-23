"""Append advisory Markdown only to an explicitly selected regular file."""

from contextlib import contextmanager
import os
from pathlib import Path
import stat

from .jsonio import InputError


def _regular(info: os.stat_result) -> bool:
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    return stat.S_ISREG(info.st_mode) and not (getattr(info, "st_file_attributes", 0) & reparse)


@contextmanager
def open_summary(path: Path):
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
            yield stream
    finally:
        os.close(descriptor)
