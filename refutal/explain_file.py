"""Read one selected saved result without following its source references."""

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import stat

from .jsonio import InputError, MAX_DOCUMENT_BYTES, decode_json

_BINARY = getattr(os, "O_BINARY", 0)
_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
_REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
_DIRECTORY_FD = bool(_DIRECTORY and os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd)


def _is_reparse(info: os.stat_result) -> bool:
    return bool(getattr(info, "st_file_attributes", 0) & _REPARSE)


def _regular(info: os.stat_result) -> bool:
    return stat.S_ISREG(info.st_mode) and not _is_reparse(info)


def _directory_identity(path: Path) -> os.stat_result:
    # Windows may spell a regular directory using an 8.3 alias. Comparing
    # path spellings rejects it; lstat identifies actual filesystem links.
    for component in reversed((path, *path.parents)):
        info = component.lstat()
        if not stat.S_ISDIR(info.st_mode) or _is_reparse(info):
            raise InputError("saved result directory must not use a link")
    return info


@dataclass(frozen=True)
class EvidenceFile:
    """One selected file and its checked directory."""

    path: Path
    directory: os.stat_result
    directory_fd: int | None

    def _open_child(self, name: str, flags: int, mode: int = 0o600) -> int:
        if name in ("", ".", "..") or any(char in name for char in ("/", "\\", ":")):
            raise InputError("saved result child name is not portable")
        if self.directory_fd is not None:
            return os.open(name, flags, mode, dir_fd=self.directory_fd)
        if not os.path.samestat(self.directory, _directory_identity(self.path.parent)):
            raise InputError("saved result directory changed")
        return os.open(self.path.parent / name, flags, mode)

    def read(self) -> object:
        try:
            if self.directory_fd is not None:
                before = os.stat(self.path.name, dir_fd=self.directory_fd, follow_symlinks=False)
            else:
                before = self.path.lstat()
            if not _regular(before):
                raise InputError("saved result must be a regular file, not a link")
            fd = self._open_child(self.path.name, os.O_RDONLY | _NOFOLLOW | _NONBLOCK | _BINARY)
            with os.fdopen(fd, "rb") as file:
                opened = os.fstat(file.fileno())
                if not _regular(opened) or not os.path.samestat(opened, before):
                    raise InputError("saved result changed while opening")
                data = file.read(MAX_DOCUMENT_BYTES + 1)
            if len(data) > MAX_DOCUMENT_BYTES:
                raise InputError("saved result exceeds the 8 MiB limit")
        except OSError as exc:
            raise InputError("could not read the selected saved result") from exc
        try:
            return decode_json(data)
        except (ValueError, RecursionError) as exc:
            raise InputError("invalid saved result JSON") from exc

    def save(self, payload: bytes) -> None:
        """Create one private sibling without overwriting files or links."""
        name = self.path.name + ".explanation.txt"
        try:
            fd = self._open_child(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _NOFOLLOW | _BINARY)
        except FileExistsError as exc:
            raise InputError("explanation already exists; use --stdout-only to print again") from exc
        except OSError as exc:
            raise InputError("could not create the sibling explanation") from exc
        try:
            with os.fdopen(fd, "wb") as file:
                if file.write(payload) != len(payload):
                    raise OSError("incomplete explanation")
        except OSError as exc:
            raise InputError("could not finish writing the sibling explanation") from exc


@contextmanager
def open_evidence(path: Path):
    """Anchor sibling access in the same directory when the OS supports it."""
    fd = None
    try:
        try:
            absolute = Path(os.path.abspath(path))
            parent = absolute.parent
            directory = _directory_identity(parent)
            if _DIRECTORY_FD:
                fd = os.open(parent, os.O_RDONLY | _DIRECTORY | _NOFOLLOW)
                if not os.path.samestat(directory, os.fstat(fd)):
                    raise InputError("saved result directory changed")
        except OSError as exc:
            raise InputError("could not open the saved result directory") from exc
        yield EvidenceFile(absolute, directory, fd)
    finally:
        if fd is not None:
            os.close(fd)
