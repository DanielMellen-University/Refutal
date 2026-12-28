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

def transition(state, action, window):
    """Independent finite mirror of quiescent focus, using IDs not pointers."""
    stack, hidden, active = state
    ordered = list(stack)
    invisible = set(hidden)
    if action == "create":
        if window in ordered:
            return None
        ordered.append(window)
        active = window
    elif window not in ordered:
        return None
    elif action == "raise":
        ordered.remove(window)
        ordered.append(window)
        invisible.discard(window)
        active = window
    elif action == "close":
        ordered.remove(window)
        invisible.discard(window)
    elif action == "minimize":
        if window in invisible:
            return None
        invisible.add(window)
    else:
        raise ValueError(action)
    if action in ("close", "minimize") and window == active:
        active = next((w for w in reversed(ordered) if w not in invisible), 0)
        if active:
            ordered.remove(active)
            ordered.append(active)
    return tuple(ordered), frozenset(invisible), active


EMPTY = (), frozenset(), 0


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

    def test_focus_fixtures_close_promotes_visible_survivor(self):
        state = transition(EMPTY, "create", 1)
        state = transition(state, "create", 2)
        state = transition(state, "minimize", 2)
        state = transition(state, "create", 3)
        self.assertEqual(transition(state, "close", 3), ((2, 1), frozenset({2}), 1))

    def test_focus_fixtures_close_preserves_active_and_clears_last_visible(self):
        state = ((1, 2, 3), frozenset({1}), 3)
        self.assertEqual(transition(state, "close", 2), ((1, 3), frozenset({1}), 3))
        self.assertEqual(transition(state, "close", 3), ((1, 2), frozenset({1}), 2))
        state = ((1, 2), frozenset({1}), 2)
        self.assertEqual(transition(state, "close", 2), ((1,), frozenset({1}), 0))
        self.assertEqual(transition(EMPTY, "raise", 2), None)

    def test_focus_fixtures_minimize_restore_and_duplicate_create(self):
        state = ((1, 2), frozenset(), 2)
        state = transition(state, "minimize", 2)
        self.assertEqual(state, ((2, 1), frozenset({2}), 1))
        self.assertIsNone(transition(state, "create", 2))
        self.assertIsNone(transition(state, "minimize", 2))
        self.assertEqual(transition(state, "raise", 2), ((1, 2), frozenset(), 2))
        self.assertEqual(transition(state, "minimize", 1), ((2, 1), frozenset({1, 2}), 0))
