import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


class ReadmeTests(unittest.TestCase):
    def test_badges_link_to_ci_and_the_license(self):
        self.assertIn("actions/workflows/ci.yml/badge.svg", README)
        self.assertIn("actions/workflows/ci.yml)", README)
        self.assertIn("license-MIT", README)
        self.assertIn("](LICENSE)", README)

    def test_readme_points_at_the_current_release(self):
        self.assertIn("releases/tag/v1.0.0", README)


if __name__ == "__main__":
    unittest.main()
