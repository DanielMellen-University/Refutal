"""Find named local build tools, never fetch or install them."""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil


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
        found = shutil.which(str(directory / tool.name))
        if found:
            return Path(found).absolute()
    return None
