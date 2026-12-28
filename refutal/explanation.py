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
