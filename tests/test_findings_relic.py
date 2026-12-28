"""Portable checks for the standalone RF-011 report and models."""

from pathlib import Path
import unittest

from refutal.cbmc_source import read_pinned_source
from refutal.config import read_config

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "findings" / "specs" / "relic"
CONFIG = SPEC / "refutal.toml"


class RelicFindingsTests(unittest.TestCase):
    def test_config_loads_named_relic_guard_model(self) -> None:
        checks = {item.case.name: item for item in read_config(CONFIG)}
        item = checks["relic-integer-guards"]
        self.assertEqual(item.target, "DanielMellen-University/Relic")
        self.assertEqual(item.case.adapter, "cbmc")

    def test_all_model_sources_match_the_reviewed_pins(self) -> None:
        for item in read_config(CONFIG):
            with self.subTest(check=item.case.name):
                model = item.cbmc
                self.assertIsNotNone(model)
                self.assertIn(b"int main(void)", read_pinned_source(CONFIG, model))

    def test_report_names_target_scope_and_manifest(self) -> None:
        report = (ROOT / "findings" / "relic.md").read_text(encoding="utf-8")
        self.assertIn("2c82070d294022c2e77a7d35751849166bd7e568", report)
        self.assertIn("specs/relic/runtime.json", report)
        self.assertIn("would not prove the full runtime", report)
