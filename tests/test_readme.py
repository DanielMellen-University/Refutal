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

    def test_demo_screenshot_is_committed_and_shown(self):
        demo = ROOT / "docs" / "demo.png"
        self.assertTrue(demo.is_file())
        self.assertEqual(demo.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertIn("](docs/demo.png)", README)

    def test_architecture_diagram_and_quick_start_are_present(self):
        self.assertIn("```mermaid", README)
        self.assertIn("## Architecture", README)
        for command in ("python -m refutal list",
                        "python -m refutal run --output results.json",
                        "python -m refutal replay queue-witness.json"):
            with self.subTest(command=command):
                self.assertIn(command, README)

    def test_readme_avoids_hype_and_em_dashes(self):
        lowered = README.lower()
        for word in ("seamless", "leverage", "cutting-edge",
                     "revolutionary", "game-changing", "effortless",
                     "supercharge", "world-class"):
            with self.subTest(word=word):
                self.assertNotIn(word, lowered)
        self.assertNotIn("\u2014", README)

    def test_summary_copy_qualifies_replay_and_input_routes(self):
        # Fuzz replay executes the embedded harness; summaries must not
        # imply every witness replay is passive.
        self.assertIn("Trace and captured checker witnesses replay\n"
                      "offline", README)
        self.assertIn("replaying it rebuilds the embedded reviewed "
                      "harness and reruns the\nstored input", README)
        self.assertIn("only replay fuzz witnesses you trust", README)
        self.assertIn("not an operating-system\nsandbox", README)
        self.assertIn("a fuzz witness rebuilds and reruns its\n"
                      "  embedded reviewed harness and input", README)
        self.assertIn("`replay` is offline for trace", README)
        self.assertNotIn("replays it offline,\n  without rerunning",
                         README)
        self.assertNotIn("(`report`, `explain`,\n`replay`, `serve`)",
                         README)
        # config.py owns TOML suites; direct JSON manifests go through
        # suite.run_manifest and manifest.read_manifest.
        self.assertIn("refutal.toml suites (TOML and", README)
        self.assertIn("refutal/suite.py run_manifest", README)
        self.assertIn("direct JSON manifests", README)
        self.assertIn("`suite.run_manifest`, which reads the manifest "
                      "with\n`manifest.read_manifest`", README)
        self.assertNotIn("refutal.toml suites and<br/>JSON manifests",
                         README)
        # Quick start: serve is long-running, so it comes after replay.
        self.assertLess(
            README.index("python -m refutal replay queue-witness.json"),
            README.index("python -m refutal serve results.json "
                         "queue-witness.json"))

    def test_development_section_comes_after_the_adapters(self):
        self.assertLess(README.index("## Fuzzing reviewed harnesses"),
                        README.index("## Development"))
        self.assertLess(README.index("## Development"),
                        README.index("## License"))


if __name__ == "__main__":
    unittest.main()
