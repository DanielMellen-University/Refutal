import json
from pathlib import Path
import unittest

from refutal.config import read_config
from refutal.kani_discovery import discover_harnesses
from refutal.kani_source import read_kani_source

from test_cli import invoke

FIXTURES = Path(__file__).resolve().parents[1] / "examples" / "kani"
CONFIG = FIXTURES / "refutal.toml"


class KaniFixtureTests(unittest.TestCase):
    def test_checked_in_fixture_pin_and_discovery_are_portable(self):
        check, = read_config(CONFIG)
        source = read_kani_source(CONFIG, check.kani)
        self.assertEqual(discover_harnesses(source), ("sample_passes", "sample_fails"))
        self.assertIn("sample <= 3", source)
        self.assertIn("sample < 3", source)

    def test_actual_cli_defaults_to_no_kani_execution(self):
        result = invoke("run", "--config", CONFIG, "--strict", "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        row, = json.loads(result.stdout)["results"]
        self.assertEqual(row["scope"], "not_run")
        self.assertIn("--allow-kani", row["reason"])

    def test_optional_real_kani_exercises_both_fixture_harnesses_only(self):
        import os
        from tempfile import TemporaryDirectory

        from refutal.kani_install import find_kani

        if find_kani(FIXTURES, os.environ) is None:
            self.skipTest("preinstalled Kani 0.69.0 unavailable; no native solver run")
        with TemporaryDirectory() as temp:
            root = Path(temp)
            witness, generated = root / "sample.json", root / "playback.rs"
            invoke_result = invoke("run", "--config", CONFIG, "--allow-kani", "--strict", "--json", "--witness", witness)
            self.assertEqual(invoke_result.returncode, 1, invoke_result.stdout + invoke_result.stderr)
            results = json.loads(invoke_result.stdout)["results"]
            self.assertEqual([(row["check"], row["outcome"]) for row in results],
                             [("sample::sample_passes", "proved"), ("sample::sample_fails", "counterexample")])
            self.assertIn("sample.rs", results[-1]["counterexample"]["detail"])
            record = json.loads(witness.read_text(encoding="utf-8"))
            self.assertEqual(record["bytes"], [[3]])
            result = invoke("replay", witness, "--rust-test", generated)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("vec![3],", generated.read_text(encoding="utf-8"))
