"""Exercise the real CLI in a separate process using trusted example traces."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def invoke(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "refutal", "run", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=20,
        check=False,
    )


class AdvisoryEntryTests(unittest.TestCase):
    def test_counterexample_advises_only_when_selected_and_remains_a_counterexample(self):
        flags = ("--config", "refutal.toml", "--check", "queue-counterexample", "--json")
        default = invoke(*flags)
        strict = invoke(*flags, "--strict")
        advisory = invoke(*flags, "--warn-only", "--github-annotations")
        self.assertEqual([result.returncode for result in (default, strict, advisory)], [0, 1, 0])
        self.assertEqual(default.stderr, "")
        self.assertEqual(strict.stderr, "")
        self.assertEqual(advisory.stderr.count("::warning title=Refutal advisory::"), 1)
        for result in (default, strict, advisory):
            finding = json.loads(result.stdout)["results"][0]
            self.assertEqual(finding["outcome"], "counterexample")
            self.assertEqual(finding["counterexample"]["step"], 2)
            self.assertEqual(finding["counterexample"]["invariant"], "capacity")

    def test_summary_example_uses_the_existing_file_and_reports_both_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            summary = Path(temp, "step-summary")
            summary.write_text("prior\n", encoding="utf-8")
            result = invoke(
                "--config", "refutal.toml", "--check", "queue-safe", "--check", "queue-counterexample",
                "--warn-only", "--github-annotations", "--github-summary", str(summary),
            )
            markdown = summary.read_text(encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("WARNING COUNTEREXAMPLE", result.stdout)
        self.assertTrue(markdown.startswith("prior\n"))
        self.assertIn("| `queue-safe`", markdown)
        self.assertIn("`counterexample (warning)`", markdown)
        self.assertIn("1 proved, 1 counterexample, 0 error, 0 skipped", markdown)
