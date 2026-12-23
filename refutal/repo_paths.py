"""Resolve explicit local workspace boundaries without following links."""

import os
from pathlib import Path, PurePosixPath
import stat

from .jsonio import InputError


def safe_parts(relative: str) -> tuple[str, ...]:
    parts = tuple(relative.split("/"))
    if any(
        part in ("", ".", "..")
        or any(ord(char) < 32 or char in '\\:<>|"*?' for char in part)
        or part.endswith((" ", "."))
        for part in parts
    ):
        raise InputError(f"expected a portable relative path, got {relative!r}")
    return PurePosixPath(*parts).parts


def checked_mode(path: Path) -> int:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(
        stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0,
    ):
        raise InputError(f"symbolic links and reparse points are not allowed: {path.name!r}")
    return info.st_mode


def contained_path(root: Path, relative: str) -> Path:
    cursor = root
    for part in safe_parts(relative):
        cursor /= part
        checked_mode(cursor)
    return cursor


def local_target(workspace: Path, relative: str) -> Path:
    root = workspace.absolute()
    try:
        actual = root.resolve(strict=True)
        if os.path.normcase(str(actual)) != os.path.normcase(str(root)) or not stat.S_ISDIR(checked_mode(root)):
            raise InputError("workspace must be an existing real directory without linked ancestors")
        target = root if relative == "." else contained_path(root, relative)
        if not stat.S_ISDIR(checked_mode(target)):
            raise InputError("target must be a directory")
        return target
    except OSError as exc:
        raise InputError(f"local workspace or target was unavailable: {exc.strerror or type(exc).__name__}") from exc
