import json
import unittest

from refutal.report import render_json, render_text
from refutal.runner import Result, Violation


class ReportTests(unittest.TestCase):
    def test_text_and_json_agree_on_case_and_step(self):
        outcomes = [Result("queue\nwatch", "fail", 2, Violation(1, "capacity", "too big")), Result("proof", "unavailable")]
        text = render_text(outcomes)
        self.assertIn(r"'queue\nwatch': step 1, invariant 'capacity': too big", text)
        self.assertIn("1 fail", text)
        data = json.loads(render_json(outcomes))
        self.assertEqual(data["version"], 1)
        self.assertEqual([item["status"] for item in data["results"]], ["fail", "unavailable"])
        self.assertEqual(data["results"][0]["violation"]["step"], 1)
