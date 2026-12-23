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

    def test_integer_range_includes_boundaries_and_rejects_bool_and_float(self):
        invariant = rule("integer_range", minimum=0, maximum=3)
        for value in (0, 3):
            self.assertIsNone(invariant.violation({"x": value}))
        for value in (-1, 4, False, 1.0):
            self.assertIn("expected integer", invariant.violation({"x": value}))
        with self.assertRaisesRegex(InputError, "integer bounds"):
            rule("integer_range", minimum=4, maximum=3)

    def test_nondecreasing_uses_adjacent_steps(self):
        invariant = rule("nondecreasing")
        self.assertIsNone(invariant.violation({"x": 2}))
        self.assertIsNone(invariant.violation({"x": 2}, {"x": 2}))
        self.assertIn("fell from 3 to 2", invariant.violation({"x": 2}, {"x": 3}))
        self.assertIn("expected integer", invariant.violation({"x": None}))
