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


if __name__ == "__main__":
    unittest.main()
