import unittest

from refutal.invariants import parse_invariant
from refutal.jsonio import InputError


def rule(operation, **parameters):
    return parse_invariant({"name": "check", "field": "x", "rule": operation, **parameters})


class InvariantTests(unittest.TestCase):
    def test_present_accepts_null_but_not_missing_field(self):
        invariant = rule("present")
        self.assertIsNone(invariant.violation({"x": None}))
        self.assertIn("missing", invariant.violation({}))

    def test_strict_invariant_schema_rejects_unknown_fields(self):
        with self.assertRaisesRegex(InputError, "unknown invariant rule"):
            rule("typo")
        with self.assertRaisesRegex(InputError, "incorrect fields"):
            rule("present", extra=42)

    def test_equals_uses_structural_json_equality_not_python_coercion(self):
        invariant = rule("equals", expected={"a": [1], "b": True})
        self.assertIsNone(invariant.violation({"x": {"b": True, "a": [1]}}))
        self.assertIn("expected", invariant.violation({"x": {"a": [1], "b": 1}}))
        self.assertIn("expected", invariant.violation({"x": {"a": [1.0], "b": True}}))
