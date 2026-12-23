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
