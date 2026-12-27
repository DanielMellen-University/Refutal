"""Read one digest-pinned fuzz harness without executing it."""

import hashlib
from pathlib import Path
import stat

from .fuzz_model import FuzzModel
from .jsonio import InputError
from .repo_paths import checked_mode, contained_path
from .repo_snapshot import Entry, read_entry

MAX_HARNESS_BYTES = 256 * 1024


def verify_harness_bytes(data: bytes, sha256: str) -> bytes:
    if not data or hashlib.sha256(data).hexdigest() != sha256:
        raise InputError("fuzz harness is empty or its SHA-256 no longer matches the reviewed pin")
    return data


def read_pinned_harness(config: Path, model: FuzzModel) -> bytes:
    try:
        root = config.absolute().parent.resolve(strict=True)
        path = contained_path(root, model.source)
        mode = checked_mode(path)
        info = path.lstat()
        if not stat.S_ISREG(mode) or info.st_nlink != 1:
            raise InputError("fuzz harness source must be a regular, unlinked file")
        if info.st_size > MAX_HARNESS_BYTES:
            raise InputError(f"fuzz harness exceeds {MAX_HARNESS_BYTES} bytes")
        with read_entry(root, Entry(model.source, info)) as handle:
            data = handle.read(MAX_HARNESS_BYTES + 1)
    except OSError as exc:
        raise InputError(f"could not read fuzz harness: {exc.strerror or type(exc).__name__}") from exc
    if len(data) > MAX_HARNESS_BYTES:
        raise InputError(f"fuzz harness exceeds {MAX_HARNESS_BYTES} bytes")
    return verify_harness_bytes(data, model.sha256)
