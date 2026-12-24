"""Synthetic literal data is never interpreted as an Actions command."""

import json
import unittest

from refutal.github_advisory import display_text, protect_log_text


class LiteralGitHubOutputTests(unittest.TestCase):
    def test_legacy_marker_is_neutralized_without_changing_json_value(self):
        value = r"path\##[example]" + "\tdata"
        original = json.dumps({"name": value})
        safe = protect_log_text(original, json_document=True)
        self.assertNotIn("##[", safe)
        self.assertEqual(json.loads(safe), {"name": value})
        self.assertEqual(protect_log_text("name ##[example]"), r"name \x23\x23[example]")

    def test_display_is_single_line_and_bounded(self):
        value = "literal\r\n\t\u202edata" + "x" * 4096
        shown = display_text(value, 40)
        self.assertNotIn("\n", shown)
        self.assertNotIn("\r", shown)
        self.assertIn(r"\u202e", shown)
        self.assertTrue(shown.endswith("..."))
        self.assertLessEqual(len(shown), 40)

    def test_annotation_uses_a_fixed_header_and_escaped_message(self):
        from refutal.github_advisory import escape_annotation_data, warning_annotation

        self.assertEqual(escape_annotation_data("Value %0A\r\n"), "Value %250A%0D%0A")
        line = warning_annotation("data%, delimiter::marker\r\nliteral ##[example]")
        self.assertTrue(line.startswith("::warning title=Refutal advisory::"))
        self.assertIn("data%25,", line)
        self.assertIn(r"\x0d\x0a", line)
        self.assertNotIn("\n", line)
        self.assertNotIn("##[", line)

    def test_annotation_cap_reports_the_omitted_counterexamples(self):
        from refutal.github_advisory import MAX_ANNOTATIONS, annotations
        from test_advisory import finding

        self.assertEqual(annotations([finding("proved"), finding("skipped"), finding("error")]), ())
        rows = annotations([finding("counterexample")] * 20)
        self.assertEqual(len(rows), MAX_ANNOTATIONS)
        self.assertTrue(all(row.startswith("::warning title=Refutal advisory::") for row in rows))
        self.assertIn("11 additional counterexamples", rows[-1])

    def test_markdown_cells_cannot_start_links_markup_or_extra_table_rows(self):
        from refutal.github_advisory import markdown_cell

        raw = "name | `inline` <tag> & [label](https://example.invalid)\nsecond line"
        literal = markdown_cell(raw)
        self.assertEqual(literal.count("`"), 2)
        self.assertNotIn("|", literal)
        self.assertNotIn("<tag>", literal)
        self.assertNotIn("\n", literal)
        self.assertIn(r"\x7c", literal)
        self.assertLessEqual(len(markdown_cell("x" * 400, limit=60)), 62)

    def test_summary_lists_every_true_outcome_and_scope(self):
        from refutal.github_advisory import render_summary
        from test_advisory import finding

        items = [
            finding("proved", check="safe"),
            finding("counterexample", check="unsafe"),
            finding("error", check="unreadable", reason="trace input was not readable"),
            finding("skipped", check="optional", reason="not checked"),
        ]
        rendered = render_summary(items)
        for name in ("safe", "unsafe", "unreadable", "optional"):
            self.assertIn(f"`{name}`", rendered)
        self.assertIn("counterexample (warning)", rendered)
        self.assertIn("step 2", rendered)
        self.assertIn("observed_trace", rendered)
        self.assertIn("1 proved, 1 counterexample, 1 error, 1 skipped", rendered)
        self.assertIn("A skipped check was not verified", rendered)

    def test_ui_evidence_is_bounded_before_annotation_and_summary_composition(self):
        from refutal.github_advisory import annotations, render_summary
        from refutal.runner import Violation
        from test_advisory import finding

        item = finding("counterexample", counterexample=Violation(2, "same", "observed: " + "%" * 200_000))
        warning, = annotations([item])
        summary = render_summary([item])
        self.assertIn("step 2", warning)
        self.assertLess(len(warning), 1200)
        self.assertLess(len(summary), 1200)
        self.assertTrue(warning.endswith("..."))
        self.assertIn("counterexample (warning)", summary)
