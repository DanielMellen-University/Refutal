"""Detect compatible source language and required check targets locally."""

from pathlib import Path
import stat

from .jsonio import InputError
from .repo_adapter import Language, Recipe
from .repo_paths import checked_mode, contained_path
from .repo_snapshot import inventory


_SOURCE_SUFFIXES = {
    Language.C: frozenset((".c",)),
    Language.CPP: frozenset((".cc", ".cpp", ".cxx")),
    Language.RUST: frozenset((".rs",)),
    Language.RELIC: frozenset((".relic",)),
}


def locate(recipe: Recipe, root: Path) -> tuple[str, ...]:
    for marker in recipe.markers:
        try:
            mode = checked_mode(contained_path(root, marker))
            expected = stat.S_ISREG if "." in marker.rsplit("/", 1)[-1] else stat.S_ISDIR
            if not expected(mode):
                raise InputError(f"target marker has the wrong type: {marker!r}")
        except OSError as exc:
            raise InputError(f"target is missing required marker {marker!r}") from exc
    return recipe.markers


def detect(recipe: Recipe, root: Path) -> Language:
    """Recognize the declared target by its language-specific local markers."""
    locate(recipe, root)
    suffixes = _SOURCE_SUFFIXES[recipe.language]
    if not any(
        not entry.directory and Path(entry.relative).suffix.lower() in suffixes
        for entry in inventory(root)
    ):
        raise InputError(f"declared target has no visible {recipe.language} source in its local tree")
    return recipe.language
