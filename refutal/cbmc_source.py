"""Snapshot one explicitly approved model without running a checkout."""

import hashlib
from pathlib import Path
import stat

from .cbmc_model import CbmcModel
from .jsonio import InputError
from .repo_paths import checked_mode, contained_path
from .repo_snapshot import Entry, read_entry

MAX_MODEL_BYTES = 256 * 1024


def read_pinned_source(config: Path, model: CbmcModel) -> bytes:
    try:
        root = config.absolute().parent.resolve(strict=True)
        path = contained_path(root, model.source)
        mode = checked_mode(path)
        info = path.lstat()
        if not stat.S_ISREG(mode) or info.st_nlink != 1:
            raise InputError("CBMC model source must be a regular, unlinked file")
        if info.st_size > MAX_MODEL_BYTES:
            raise InputError(f"CBMC model exceeds {MAX_MODEL_BYTES} bytes")
        with read_entry(root, Entry(model.source, info)) as handle:
            data = handle.read(MAX_MODEL_BYTES + 1)
    except OSError as exc:
        raise InputError(f"could not read CBMC model: {exc.strerror or type(exc).__name__}") from exc
    if len(data) > MAX_MODEL_BYTES:
        raise InputError(f"CBMC model exceeds {MAX_MODEL_BYTES} bytes")
    if not data:
        raise InputError("CBMC model is empty or its SHA-256 no longer matches the reviewed pin")
    # Exact bytes first: a pin recorded over CRLF bytes stays valid.
    if hashlib.sha256(data).hexdigest() == model.sha256:
        return data
    # Fallback for LF pins: a Windows checkout may rewrite the model
    # with CRLF endings, so line-ending conversion alone must not look
    # like a source change. Return the matched (normalized) bytes.
    normalized = data.replace(b"\r\n", b"\n")
    if hashlib.sha256(normalized).hexdigest() == model.sha256:
        return normalized
    raise InputError("CBMC model is empty or its SHA-256 no longer matches the reviewed pin")
