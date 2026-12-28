"""Portable RF-015 source, model and report checks."""

import json
from pathlib import Path
import unittest

from refutal.config import read_config
from refutal.tlc_lex import check_standalone
from refutal.tlc_source import read_tlc_source

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "findings/specs/monolith"
REPORT = ROOT / "findings/monolith.md"
CONFIG = MODELS / "refutal.toml"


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

    def test_focus_model_adapter_and_exact_pins(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "focus-window-handoff")
        self.assertEqual(record.target, "DanielMellen-University/MONOLITH")
        self.assertEqual(record.case.adapter, "tla")
        source = read_tlc_source(MODELS, record.tla)
        check_standalone(record.tla, source)
        self.assertIn(b"FocusIsLive", source.config)

    def test_focus_config_checks_visible_stack_successor(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "focus-window-handoff")
        source = read_tlc_source(MODELS, record.tla)
        self.assertIn(b"FocusIsTop", source.config)
        self.assertIn(b"TopVisible(survivors, minimized')", source.spec)

    def test_focus_model_skips_hidden_survivors(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "focus-window-handoff")
        source = read_tlc_source(MODELS, record.tla)
        self.assertIn(b"Minimize(w)", source.spec)
        self.assertIn(b"Promote(survivors, minimized')", source.spec)

    def test_focus_profiles_separate_creation_and_live_raise(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "focus-window-handoff")
        source = read_tlc_source(MODELS, record.tla)
        self.assertIn(b"Create(w)", source.spec)
        self.assertIn(b"UniqueWindowIds", source.config)
