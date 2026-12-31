import json
import unittest

from refutal.evidence import Finding
from refutal.report import render_json, render_text, summarize_findings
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

    def test_summary_groups_by_target_and_sanitizes_report_strings(self):
        outcomes = [
            Finding("check", "z/repo", "skipped", 0, {}, "not_run", 0, None, "not\nrun"),
            Finding("check", "a/repo", "proved", 1, {}, "observed_trace", 2, None, None),
        ]
        report = summarize_findings(outcomes)
        self.assertLess(report.find("'a/repo'"), report.find("'z/repo'"))
        self.assertIn("all 2 observed steps", report)
        self.assertIn(r"not\nrun", report)


class ReportExplainLinkTests(unittest.TestCase):
    def test_summary_links_to_explanations_when_source_is_known(self):
        outcomes = [
            Finding("bounded", "example/demo", "counterexample", 1, {}, "observed_trace", 2,
                    Violation(1, "capacity", "too big"), None),
            Finding("steady", "example/demo", "proved", 1, {}, "observed_trace", 2, None, None),
        ]
        report = summarize_findings(outcomes, source="results.json")
        self.assertIn("explain: refutal explain results.json --check bounded", report)
        self.assertIn("explain: refutal explain results.json --check steady", report)
        self.assertNotIn("explain:", summarize_findings(outcomes))
