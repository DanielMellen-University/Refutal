"""Stable contracts shared by repository check adapters."""

from dataclasses import dataclass
from enum import StrEnum

from .repo_tools import ToolSpec


class Language(StrEnum):
    C = "C"
    CPP = "C++"
    RUST = "Rust"
    RELIC = "Relic"


@dataclass(frozen=True)
class Command:
    tool: ToolSpec
    args: tuple[str, ...]

    def declared_argv(self) -> tuple[str, ...]:
        return (self.tool.name, *self.args)


@dataclass(frozen=True)
class Recipe:
    language: Language
    markers: tuple[str, ...]
    build: tuple[Command, ...]
    run: tuple[Command, ...]
    artifacts: tuple[str, ...] = ()
    prerequisites: tuple[ToolSpec, ...] = ()

    @property
    def tools(self) -> tuple[ToolSpec, ...]:
        return tuple(dict.fromkeys((*self.prerequisites, *(step.tool for step in (*self.build, *self.run)))))
