"""Deterministic evaluation of explicitly supplied states."""

from dataclasses import asdict, dataclass

from .invariants import Invariant
from .trace import State


@dataclass(frozen=True)
class Violation:
    step: int
    invariant: str
    detail: str


@dataclass(frozen=True)
class Result:
    name: str
    status: str
    inspected_steps: int = 0
    violation: Violation | None = None
    reason: str | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def evaluate(name: str, invariants: tuple[Invariant, ...], states: list[State]) -> Result:
    previous = None
    for step, state in enumerate(states):
        for invariant in invariants:
            detail = invariant.violation(state, previous)
            if detail is not None:
                return Result(name, "fail", step + 1, Violation(step, invariant.name, detail))
        previous = state
    return Result(name, "pass", len(states))
