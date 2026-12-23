"""Trusted synthetic coverage for advisory output and exit semantics."""

from dataclasses import replace
import unittest

from refutal.advisory import RunMode, completed_exit
from refutal.evidence import Finding
from refutal.runner import Violation
from refutal.report import summarize_findings


def finding(outcome: str, **overrides) -> Finding:
    example = Finding(
        check="capacity-check",
        target="example/queue",
        outcome=outcome,
        duration_ms=0.0,
        tool_versions={"trace": "1"},
        scope="observed_trace",
        observed_steps=3,
        counterexample=Violation(2, "capacity", "size exceeds the configured range")
        if outcome == "counterexample" else None,
        reason=None,
    )
    return replace(example, **overrides)


class AdvisoryExitTests(unittest.TestCase):
    def test_advice_does_not_change_error_precedence(self):
        for mode in RunMode:
            with self.subTest(mode=mode):
                rows = [finding("counterexample"), finding("error", reason="input could not be read")]
                self.assertEqual(completed_exit(rows, mode), 2)

    def test_strict_mode_only_is_nonzero_for_a_reported_counterexample(self):
        rows = [finding("skipped"), finding("proved"), finding("counterexample")]
        self.assertEqual(completed_exit(rows, RunMode.STRICT), 1)
        self.assertEqual(completed_exit(rows, RunMode.NORMAL), 0)
        self.assertEqual(completed_exit(rows, RunMode.ADVISORY), 0)
        self.assertEqual(completed_exit(rows[:2], RunMode.STRICT), 0)

    def test_warning_keeps_observed_violation_and_counts(self):
        rows = [finding("counterexample"), finding("proved"), finding("skipped", reason="not enabled")]
        plain = summarize_findings(rows)
        advisory = summarize_findings(rows, advisory=True)
        self.assertNotIn("WARNING", plain)
        self.assertIn("WARNING COUNTEREXAMPLE", advisory)
        self.assertIn("step 2, 'capacity': size exceeds the configured range", advisory)
        self.assertIn("all 3 observed steps satisfied the configured checks", advisory)
        self.assertIn("1 proved, 1 counterexample, 0 error, 1 skipped", advisory)
