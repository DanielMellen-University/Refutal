"""Comparable repository check stages with read-only inspection by default."""

from dataclasses import dataclass
from pathlib import Path

from .repo_adapter import Language
from .repo_locate import detect, locate
from .repo_paths import local_target
from .repo_process import external_search_path
from .repo_snapshot import Pin, pin_tree
from .repo_targets import Target
from .repo_tools import resolve_tool


@dataclass(frozen=True)
class Plan:
    target: str
    repo: str
    language: Language
    markers: tuple[str, ...]
    source: Pin
    build: tuple[tuple[str, ...], ...]
    run: tuple[tuple[str, ...], ...]
    missing: tuple[str, ...]


def inspect_target(target: Target, workspace: Path, relative: str, path: str) -> Plan:
    source = local_target(workspace, relative)
    recipe = target.recipe
    language = detect(recipe, source)
    _, missing = preflight(target, source, path)
    return Plan(
        target.key, target.repo, language, locate(recipe, source), pin_tree(source),
        tuple(command.declared_argv() for command in recipe.build),
        tuple(command.declared_argv() for command in recipe.run),
        missing,
    )


def preflight(target: Target, source: Path, path: str) -> tuple[dict[str, Path], tuple[str, ...]]:
    search = external_search_path(path, source)
    paths, missing = {}, []
    for requirement in target.recipe.tools:
        exe = resolve_tool(requirement, search)
        try:
            safe = exe is not None and not exe.resolve(strict=True).is_relative_to(source)
        except (OSError, RuntimeError):
            safe = False
        if safe:
            paths[requirement.name] = exe
        else:
            missing.append(requirement.unavailable())
    return paths, tuple(missing)
