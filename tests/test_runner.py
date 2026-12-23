import unittest

from refutal.invariants import parse_invariant
from refutal.runner import evaluate


def present(name, field):
    return parse_invariant({"name": name, "field": field, "rule": "present"})


class RunnerTests(unittest.TestCase):
    def test_reports_first_step_and_declaration_order(self):
        checks = (present("z-first", "z"), present("a-second", "a"))
        result = evaluate("example", checks, [{"z": 1, "a": None}, {}, {"z": 1, "a": 2}])
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.inspected_steps, 2)
        self.assertEqual(result.violation.step, 1)
        self.assertEqual(result.violation.invariant, "z-first")

    def test_pass_reports_all_steps_and_no_violation(self):
        result = evaluate("example", (present("a", "a"),), [{"a": 1}, {"a": 2}])
        self.assertEqual(result.status, "pass")
        self.assertEqual(result.inspected_steps, 2)
        self.assertIsNone(result.violation)
