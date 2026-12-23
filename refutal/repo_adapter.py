"""Stable contracts shared by repository check adapters."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Mapping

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
    tool_paths: tuple[tuple[str, ToolSpec], ...] = ()

    def declared_argv(self) -> tuple[str, ...]:
        return (self.tool.name, *self.args, *(f"{key}=<{tool.name}>" for key, tool in self.tool_paths))

    def resolved_argv(self, tools: Mapping[str, Path]) -> tuple[str, ...]:
        return (
            str(tools[self.tool.name]), *self.args,
            *(f"{key}={tools[tool.name].as_posix()}" for key, tool in self.tool_paths),
        )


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
        steps = (*self.build, *self.run)
        bound = tuple(tool for step in steps for _, tool in step.tool_paths)
        return tuple(dict.fromkeys((*self.prerequisites, *(step.tool for step in steps), *bound)))
