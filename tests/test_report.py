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
        self.assertIn("explain: refutal explain results.json --check bounded --stdout-only", report)
        self.assertIn("explain: refutal explain results.json --check steady --stdout-only", report)
        self.assertNotIn("explain:", summarize_findings(outcomes))


class ReportTargetCountTests(unittest.TestCase):
    def test_target_heading_counts_its_outcomes(self):
        outcomes = [
            Finding("bounded", "example/demo", "counterexample", 1, {}, "observed_trace", 2,
                    Violation(1, "capacity", "too big"), None),
            Finding("steady", "example/demo", "proved", 1, {}, "observed_trace", 2, None, None),
            Finding("later", "other/repo", "skipped", 0, {}, "not_run", 0, None, "not run"),
        ]
        report = summarize_findings(outcomes)
        self.assertIn("'example/demo' (1 proved, 1 counterexample, 0 error, 0 skipped)", report)
        self.assertIn("'other/repo' (0 proved, 0 counterexample, 0 error, 1 skipped)", report)


class ReportCommandSafetyTests(unittest.TestCase):
    def test_explain_command_escapes_terminal_controls(self):
        outcomes = [Finding("bad\x1b[31mname", "example/demo", "counterexample", 1, {},
                            "observed_trace", 2, Violation(1, "capacity", "too big"), None)]
        report = summarize_findings(outcomes, source="re\x07sults.json")
        self.assertNotIn("\x1b", report)
        self.assertNotIn("\x07", report)
        self.assertIn(r"bad\x1b[31mname", report)
        self.assertIn("command omitted", report)

    def test_explain_command_omits_tab_filename_instead_of_misquoting_it(self):
        import shlex

        from refutal.report import explain_command

        command = explain_command("my\tresults.json", "example check")
        self.assertIn("command omitted", command)
        self.assertNotIn("\\x09", command)
        # A plain name still round-trips through POSIX shell parsing.
        plain = explain_command("my results.json", "example check")
        self.assertEqual(shlex.split(plain),
                         ["refutal", "explain", "my results.json",
                          "--check", "example check", "--stdout-only"])
