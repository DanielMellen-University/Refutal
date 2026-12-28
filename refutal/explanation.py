"""Common offline explanation model for saved evidence."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Location:
    """Reported source location, not a file to open."""

    file: str
    line: int


@dataclass(frozen=True)
class Step:
    """A fact observed in the saved evidence."""

    sentence: str
    location: Location | None = None


@dataclass(frozen=True)
class Explanation:
    """An ordered account of one saved finding."""

    heading: str
    steps: tuple[Step, ...]


def render(explanation: Explanation) -> str:
    """Number proven observations without renumbering recorded state indices."""
    lines = [explanation.heading]
    for number, step in enumerate(explanation.steps, 1):
        where = f" ({step.location.file}:{step.location.line})" if step.location else ""
        lines.append(f"{number}. {step.sentence}{where}")
    return "\n".join(lines)


def label(value: object) -> str:
    """Display short identifier-shaped labels, never free-form report text."""
    if not isinstance(value, str) or not 1 <= len(value) <= 64:
        return "unavailable"
    if not value.isascii() or not value[0].isalpha():
        return "unavailable"
    if not all(char.isalnum() or char in "_.:-" for char in value):
        return "unavailable"
    return value


def location(file: object, line: object) -> Location | None:
    """Use a portable basename only, without following source paths."""
    if not isinstance(file, str) or len(file) > 256 or type(line) is not int or not 1 <= line <= 1_000_000:
        return None
    if file.startswith(("/", "\\")) or "\\" in file or ":" in file:
        return None
    parts = file.split("/")
    if any(part in ("", ".", "..") or label(part) == "unavailable" for part in parts):
        return None
    return Location(parts[-1], line)
