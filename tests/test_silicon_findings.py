"""Offline contract checks for the RF-013 standalone Silicon models."""

from pathlib import Path
import unittest

from refutal.config import read_config
from refutal.kani_discovery import discover_harnesses
from refutal.kani_source import read_kani_source

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "findings" / "specs" / "silicon"
CONFIG = SPEC / "refutal.toml"


class SiliconFindingTests(unittest.TestCase):
    def test_allocation_pin_and_proof_discovery(self):
        check = next(check for check in read_config(CONFIG) if check.case.name == "allocation")
        self.assertEqual(check.target, "DanielMellen-University/Silicon")
        self.assertEqual(check.case.adapter, "kani")
        self.assertEqual(check.kani.options.unwind, 8)
        source = read_kani_source(CONFIG, check.kani)
        self.assertEqual(discover_harnesses(source), ("allocation_respects_capacity_and_first_free",))

    def test_retirement_pin_and_proof_discovery(self):
        check = next(check for check in read_config(CONFIG) if check.case.name == "retirement")
        self.assertEqual(check.kani.options.unwind, 1)
        source = read_kani_source(CONFIG, check.kani)
        self.assertEqual(discover_harnesses(source), ("retirement_only_clears_requested_live_worker",))

    def test_selection_pin_and_proof_discovery(self):
        check = next(check for check in read_config(CONFIG) if check.case.name == "selection")
        self.assertEqual(check.kani.options.unwind, 8)
        source = read_kani_source(CONFIG, check.kani)
        self.assertEqual(discover_harnesses(source), ("selection_stays_live_and_skips_no_eligible_slot",))
