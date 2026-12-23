"""Declarative checks on explicit states; no evaluation of adapter code."""

from dataclasses import dataclass
import json
from typing import Any

from .jsonio import InputError
from .trace import State

_RULE_FIELDS = {
    "present": frozenset(),
    "equals": frozenset({"expected"}),
    "integer_range": frozenset({"minimum", "maximum"}),
    "nondecreasing": frozenset(),
}


@dataclass(frozen=True)
class Invariant:
    name: str
    field: str
    rule: str
    parameters: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "field": self.field, "rule": self.rule, **self.parameters}

    def violation(self, state: State, previous: State | None = None) -> str | None:
        if self.field not in state:
            return f"field {self.field!r} is missing"
        if self.rule == "equals" and _json_repr(state[self.field]) != _json_repr(self.parameters["expected"]):
            return f"expected {self.field!r} to equal {_short(self.parameters['expected'])}, got {_short(state[self.field])}"
        if self.rule == "integer_range":
            lo, hi = self.parameters["minimum"], self.parameters["maximum"]
            if type(state[self.field]) is not int or not lo <= state[self.field] <= hi:
                return f"expected integer {self.field!r} in [{lo}, {hi}], got {_short(state[self.field])}"
        if self.rule == "nondecreasing":
            current = state[self.field]
            if type(current) is not int:
                return f"expected integer {self.field!r}, got {_short(current)}"
            if previous is not None and type(previous.get(self.field)) is int and current < previous[self.field]:
                return f"{self.field!r} fell from {previous[self.field]} to {current}"
        return None


def _json_repr(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _short(value: Any) -> str:
    rendered = _json_repr(value)
    return rendered if len(rendered) <= 160 else rendered[:157] + "..."


def parse_invariant(raw: Any) -> Invariant:
    if not isinstance(raw, dict):
        raise InputError("invariant must be an object")
    for key in ("name", "field", "rule"):
        value = raw.get(key)
        if not isinstance(value, str) or not value.strip():
            raise InputError(f"invariant {key} must be a nonempty string")
    rule = raw["rule"]
    if rule not in _RULE_FIELDS:
        raise InputError(f"unknown invariant rule {rule!r}")
    parameters = _RULE_FIELDS[rule]
    if set(raw) != {"name", "field", "rule"} | parameters:
        raise InputError(f"invariant {raw['name']!r} has incorrect fields for {rule!r}")
    if rule == "integer_range":
        lo, hi = raw["minimum"], raw["maximum"]
        if type(lo) is not int or type(hi) is not int or lo > hi:
            raise InputError("integer_range requires integer bounds with minimum <= maximum")
    return Invariant(raw["name"], raw["field"], rule, {key: raw[key] for key in parameters})
