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
