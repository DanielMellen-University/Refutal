"""Read one bounded approved Rust source, never its original Cargo files."""

import hashlib
from pathlib import Path
import stat

from .jsonio import InputError
from .kani_model import KaniModel
from .repo_paths import checked_mode, contained_path
from .repo_snapshot import Entry, read_entry

MAX_RUST_BYTES = 128 * 1024


def read_kani_source(config: Path, model: KaniModel) -> str:
    try:
        root = config.absolute().parent.resolve(strict=True)
        path = contained_path(root, model.source)
        mode = checked_mode(path)
        info = path.lstat()
        if not stat.S_ISREG(mode) or info.st_nlink != 1:
            raise InputError("Kani model must be a regular, unlinked Rust source file")
        if info.st_size > MAX_RUST_BYTES:
            raise InputError(f"Kani model exceeds {MAX_RUST_BYTES} bytes")
        with read_entry(root, Entry(model.source, info)) as handle:
            data = handle.read(MAX_RUST_BYTES + 1)
    except OSError as exc:
        raise InputError(f"could not read Kani model: {exc.strerror or type(exc).__name__}") from exc
    if len(data) > MAX_RUST_BYTES:
        raise InputError(f"Kani model exceeds {MAX_RUST_BYTES} bytes")
    if not data:
        raise InputError("Kani model is empty or its SHA-256 does not match the reviewed source")
    if hashlib.sha256(data).hexdigest() != model.sha256:
        # A Windows checkout may carry CRLF where the reviewed pin is LF.
        # Exact bytes win first (a raw CRLF pin stays valid); only then
        # try the LF-normalized form, and return the matched bytes.
        normalized = data.replace(b"\r\n", b"\n")
        if hashlib.sha256(normalized).hexdigest() != model.sha256:
            raise InputError("Kani model is empty or its SHA-256 does not match the reviewed source")
        data = normalized
    try:
        return data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise InputError("Kani model must be UTF-8 Rust source") from exc
