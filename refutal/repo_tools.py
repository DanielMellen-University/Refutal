"""Find named local build tools, never fetch or install them."""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil

_WINDOWS_NATIVE_TOOLS = os.name == "nt"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    install: str

    def unavailable(self) -> str:
        return f"missing tool {self.name!r}; {self.install}"


def resolve_tool(tool: ToolSpec, search_path: str) -> Path | None:
    # Require an explicit absolute PATH entry. A repository's cwd and empty or
    # relative PATH entries must not resolve a same-named executable.
    for entry in search_path.split(os.pathsep):
        directory = Path(entry)
        forbidden = not directory.is_absolute() or not directory.is_dir()
        if forbidden:
            continue
        # Python 3.11 may not apply PATHEXT when given an absolute path.
        # Explicitly select a native executable, never a .bat or .cmd file.
        name = tool.name
        if _WINDOWS_NATIVE_TOOLS:
            if Path(name).suffix.lower() not in ("", ".exe"):
                continue
            if not name.lower().endswith(".exe"):
                name += ".exe"
        found = shutil.which(str(directory / name))
        if found:
            return Path(found).absolute()
    return None
