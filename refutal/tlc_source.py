"""Verify exact checked-in TLA+ inputs before using a disposable copy."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import stat

from .jsonio import InputError
from .repo_paths import checked_mode, contained_path
from .repo_snapshot import Entry, read_entry
from .tlc_model import TlcModel

MAX_SPEC_BYTES = 128 * 1024
MAX_CONFIG_BYTES = 32 * 1024


@dataclass(frozen=True)
class TlcSource:
    spec: bytes
    config: bytes


def _read(root: Path, path: str, digest: str, limit: int, label: str) -> bytes:
    try:
        selected = contained_path(root, path)
        mode = checked_mode(selected)
        info = selected.lstat()
        if not stat.S_ISREG(mode) or info.st_nlink != 1:
            raise InputError(f"TLC {label} must be a regular, unlinked file")
        if info.st_size > limit:
            raise InputError(f"TLC {label} exceeds {limit} bytes")
        with read_entry(root, Entry(path, info)) as stream:
            data = stream.read(limit + 1)
    except OSError as exc:
        raise InputError(f"could not read TLC {label}: {exc.strerror or type(exc).__name__}") from exc
    if len(data) > limit:
        raise InputError(f"TLC {label} exceeds {limit} bytes")
    if not data:
        raise InputError(f"TLC {label} is empty or does not match its reviewed SHA-256")
    if hashlib.sha256(data).hexdigest() != digest:
        # A Windows checkout may carry CRLF where the reviewed pin is LF.
        # Exact bytes win first (a raw CRLF pin stays valid); only then
        # try the LF-normalized form, and return the matched bytes.
        normalized = data.replace(b"\r\n", b"\n")
        if hashlib.sha256(normalized).hexdigest() != digest:
            raise InputError(f"TLC {label} is empty or does not match its reviewed SHA-256")
        data = normalized
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise InputError(f"TLC {label} must be UTF-8") from exc
    if any(ord(c) < 32 and c not in "\t\r\n" for c in text) or "\x7f" in text:
        raise InputError(f"TLC {label} contains invalid control characters")
    return data


def read_tlc_source(root: Path, model: TlcModel) -> TlcSource:
    return TlcSource(
        _read(root, model.spec, model.spec_sha256, MAX_SPEC_BYTES, "spec"),
        _read(root, model.config, model.config_sha256, MAX_CONFIG_BYTES, "config"),
    )
