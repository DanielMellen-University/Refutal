import subprocess
import sys
import unittest
from pathlib import Path

import refutal

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_version_flag_reports_package_version(self):
        result = subprocess.run(
            [sys.executable, "-m", "refutal", "--version"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"refutal {refutal.__version__}")

    def test_pyproject_version_matches_runtime_version(self):
        text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{refutal.__version__}"', text)
        self.assertEqual(refutal.__version__, "1.0.0")

    def test_example_suites_list_without_native_tools(self):
        expected = {
            "cbmc": ["sample-pass", "sample-fail"],
            "kani": ["sample"],
            "tla": ["sample-pass", "sample-fail"],
            "fuzz": ["python-crash", "python-safe", "c-crash",
                     "c-libfuzzer-crash", "rust-crash"],
        }
        for name, checks in expected.items():
            with self.subTest(example=name):
                config = ROOT / "examples" / name / "refutal.toml"
                result = subprocess.run(
                    [sys.executable, "-m", "refutal", "list",
                     "--config", str(config)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                for check in checks:
                    self.assertIn(f"'{check}'", result.stdout)

    def test_readme_covers_the_release_topics(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
        for topic in ("install", "configuration", "cbmc", "kani", "tlc",
                      "fuzz", "warn-only", "report", "dashboard",
                      "replay", "changelog"):
            with self.subTest(topic=topic):
                self.assertIn(topic, readme)

    def test_changelog_has_a_section_for_this_version(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"## [{refutal.__version__}]", changelog)

    def test_release_docs_keep_replay_and_outcome_claims_precise(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("replay offline", changelog)
        self.assertIn("fuzz replay", changelog)
        self.assertIn("rebuilds the saved harness", changelog)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        outcome_row = next(
            line for line in readme.splitlines()
            if line.startswith("| `proved` |")
        )
        self.assertIn("fuzz_campaign", outcome_row)
        self.assertIn("no crash was found", outcome_row)
        self.assertIn("not a proof", outcome_row)

        warn_only = readme.split("intentionally incompatible", 1)[1]
        warn_only = warn_only.split("\n\n", 1)[0]
        for flag in ("--strict", "--allow-cbmc", "--allow-kani",
                     "--allow-tlc", "--allow-fuzz"):
            with self.subTest(flag=flag):
                self.assertIn(flag, warn_only)


if __name__ == "__main__":
    unittest.main()
