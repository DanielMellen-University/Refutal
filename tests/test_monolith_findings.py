"""Portable RF-015 source, model and report checks."""

import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "findings/specs/monolith"
REPORT = ROOT / "findings/monolith.md"


class MonolithFindingsTests(unittest.TestCase):
    def test_exact_target_provenance(self):
        pin = json.loads((MODELS / "source-pin.json").read_bytes())
        self.assertEqual(pin["repository"], "DanielMellen-University/MONOLITH")
        self.assertRegex(pin["commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(pin["tree"], r"^[0-9a-f]{40}$")
        self.assertIn(pin["commit"], REPORT.read_text(encoding="utf-8"))
        self.assertIn(pin["tree"], REPORT.read_text(encoding="utf-8"))
        self.assertEqual(len(pin["files"]), 4)
        for path, record in pin["files"].items():
            self.assertTrue(path.startswith("src/"))
            self.assertRegex(record["blob"], r"^[0-9a-f]{40}$")
            self.assertRegex(record["lines"], r"^\d+-\d+(,\d+-\d+)*$")
