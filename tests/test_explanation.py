import unittest

from refutal.explanation import Explanation, Location, Step, render


class ExplanationTests(unittest.TestCase):
    def test_ordinary_numbering_keeps_reported_index(self):
        explanation = Explanation("Queue bound", (
            Step("The trace recorded state 0."),
            Step("The bound failed at recorded step 3.", Location("queue.c", 14)),
        ))
        self.assertEqual(render(explanation), (
            "Queue bound\n1. The trace recorded state 0.\n"
            "2. The bound failed at recorded step 3. (queue.c:14)"
        ))

    def test_source_metadata_never_displays_host_or_traversal_paths(self):
        from refutal.explanation import label, location

        self.assertEqual(label("queue.bound.1"), "queue.bound.1")
        for unsafe in ("secret value", "name\nline", "x\x1b[2J", "a/b", "a" * 65):
            with self.subTest(unsafe=unsafe):
                self.assertEqual(label(unsafe), "unavailable")
        self.assertEqual(location("examples/queue.c", 14), Location("queue.c", 14))
        for unsafe in ("/home/account/file.c", "../file.c", "C:\\tmp\\file.c", "a//file.c"):
            with self.subTest(unsafe=unsafe):
                self.assertIsNone(location(unsafe, 14))
        self.assertIsNone(location("queue.c", True))

    def test_saved_report_distinguishes_missing_trace_from_failed_check(self):
        from refutal.evidence import Finding
        from refutal.explain_findings import from_finding
        from refutal.runner import Violation

        finding = Finding(
            "queue", "private/demo", "counterexample", 0.0, {}, "bounded_cbmc", 3,
            Violation(2, "queue.bound", "private details"), "literal reason",
        )
        self.assertEqual(render(from_finding(finding)), (
            "CBMC: queue\n"
            "1. The saved result records 3 observed steps, not their inputs or state changes.\n"
            "2. The check queue.bound failed at recorded step 2."
        ))

    def test_report_preserves_known_incomplete_scope_without_echoing_reason(self):
        from refutal.evidence import Finding
        from refutal.explain_findings import from_finding
        from refutal.runner import Violation

        row = Finding(
            "queue", "demo", "counterexample", 0.0, {}, "bounded_cbmc", 1,
            Violation(0, "queue.bound", "hidden"),
            "hidden; other execution paths reached unwind 8, so verification is incomplete",
        )
        output = render(from_finding(row))
        self.assertIn("verification is incomplete.", output)
        self.assertNotIn("hidden", output)

    def test_report_does_not_infer_an_unwind_from_unrelated_text(self):
        from dataclasses import replace
        from refutal.evidence import Finding
        from refutal.explain_findings import from_finding
        from refutal.runner import Violation

        row = Finding("queue", "demo", "counterexample", 0.0, {}, "bounded_cbmc", 1,
                      Violation(0, "queue.bound", "omitted"), None)
        for reason in (
            "could not read metadata, so verification is incomplete",
            "other execution paths reached unwind 8, so verification is incomplete; unrelated",
            "other execution paths reached unwind zero, so verification is incomplete",
        ):
            with self.subTest(reason=reason):
                self.assertNotIn("unwind", render(from_finding(replace(row, reason=reason))))
