"""Offline checks for the Silicon findings lane (RF-013)."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = ROOT / "findings" / "specs" / "silicon"
REPORT = ROOT / "findings" / "silicon.md"
PIN = "8a086280e902f0850cf5536b324b686189d775d4"

CHECKS = {
    "silicon-task-allocation": ("allocation_respects_capacity_and_first_free", 8),
    "silicon-task-retirement": ("retirement_only_clears_requested_live_worker", 1),
    "silicon-task-selection": ("selection_stays_live_and_skips_no_eligible_slot", 8),
}


class SiliconModelTests(unittest.TestCase):
    def test_adapter_accepts_the_pinned_harnesses(self):
        from refutal.config import read_config
        from refutal.kani_discovery import discover_harnesses
        from refutal.kani_source import read_kani_source

        config = SPEC_DIR / "refutal.toml"
        checks = read_config(config)
        self.assertEqual([check.case.name for check in checks], list(CHECKS))
        for check in checks:
            with self.subTest(check=check.case.name):
                harness, unwind = CHECKS[check.case.name]
                self.assertEqual(check.target, "DanielMellen-University/Silicon")
                self.assertEqual(check.case.adapter, "kani")
                self.assertEqual(check.kani.options.unwind, unwind)
                source = read_kani_source(config, check.kani)
                self.assertIn(harness, discover_harnesses(source))
                self.assertIn("kani::any()", source)
