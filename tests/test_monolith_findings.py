"""Portable RF-015 source, model and report checks."""

from hashlib import sha256
from itertools import product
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

def reachable_focus(slots):
    queued = [EMPTY]
    seen = {EMPTY}
    edges = 0
    for state in queued:
        stack, hidden, active = state
        for action in ("create", "raise", "close", "minimize"):
            for window in range(1, slots + 1):
                after = transition(state, action, window)
                if after is None:
                    continue
                order, invisible, selected = after
                visible = [candidate for candidate in order if candidate not in invisible]
                if (len(order) != len(set(order)) or invisible - set(order)
                        or selected != (visible[-1] if visible else 0)):
                    raise AssertionError((state, action, window, after))
                if action == "close" and window != active and selected != active:
                    raise AssertionError(("changed nonfocused close", state, after))
                if action == "close" and window in order:
                    raise AssertionError(("retained closed window", state, after))
                if action == "raise" and (window in invisible or selected != window):
                    raise AssertionError(("raise did not restore", state, after))
                if action == "minimize" and (window not in invisible or selected == window):
                    raise AssertionError(("minimized window still active", state, after))
                if stack and not set(hidden) <= set(stack):
                    raise AssertionError(("bad predecessor hidden state", state))
                edges += 1
                if after not in seen:
                    seen.add(after)
                    queued.append(after)
    return len(seen), edges

BYTE_LIMIT = 16777216
LINE_LIMIT = 65536


def boundaries(limit):
    return (0, 1, limit - 1, limit, limit + 1)


def document_fixture_results():
    """Compare a remainder-based mirror with plain unbounded arithmetic."""
    byte_points, line_points = boundaries(BYTE_LIMIT), boundaries(LINE_LIMIT)
    cases = 0
    for current, incoming in product(byte_points, repeat=2):
        fits = current <= BYTE_LIMIT and incoming <= BYTE_LIMIT - current
        assert fits == (current + incoming <= BYTE_LIMIT)
        cases += 1
    for separators in line_points:
        assert (separators < LINE_LIMIT) == (separators + 1 <= LINE_LIMIT)
        cases += 1
    for lines, a, b in product(line_points, byte_points, byte_points):
        sep = max(0, lines - 1)
        fits = (lines <= LINE_LIMIT and sep <= BYTE_LIMIT
                and a <= BYTE_LIMIT - sep and b <= BYTE_LIMIT - sep - a)
        assert fits == (lines <= LINE_LIMIT and sep + a + b <= BYTE_LIMIT)
        cases += 1
    for points, cap, as_lines in ((byte_points, BYTE_LIMIT, False),
                                  (line_points, LINE_LIMIT, True)):
        for current, removed, inserted in product(points, repeat=3):
            current = max(1, current) if as_lines else current
            removable = current - int(as_lines)
            retained = current - removed
            fits = removed <= removable and retained <= cap and inserted <= cap - retained
            assert fits == (removed <= removable and retained + inserted <= cap)
            cases += 1
    return cases


class MonolithFindingsTests(unittest.TestCase):
    def test_exact_target_provenance(self):
        pin = json.loads((MODELS / "source-pin.json").read_bytes())
        self.assertEqual(pin["repository"], "DanielMellen-University/MONOLITH")
        self.assertRegex(pin["commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(pin["tree"], r"^[0-9a-f]{40}$")
        self.assertIn(pin["commit"], REPORT.read_text(encoding="utf-8"))
        self.assertIn(pin["tree"], REPORT.read_text(encoding="utf-8"))
        self.assertEqual(len(pin["files"]), 6)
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

    def test_finite_focus_mirror_reaches_all_one_window_states(self):
        self.assertEqual(reachable_focus(1), (3, 6))

    def test_finite_focus_mirror_checks_multiwindow_transition_constraints(self):
        states, edges = reachable_focus(3)
        self.assertGreater(states, 50)
        self.assertGreater(edges, 350)

    def test_focus_model_has_pinned_one_and_three_slot_profiles(self):
        checks = {entry.case.name: entry for entry in read_config(CONFIG)}
        for name, slots in (("focus-single-window", 1), ("focus-window-handoff", 3)):
            record = checks[name]
            source = read_tlc_source(MODELS, record.tla)
            check_standalone(record.tla, source)
            self.assertIn(f"Slots = {slots}".encode(), source.config)

    def test_document_model_is_pinned_and_uses_production_caps(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "document-text-budget")
        source = read_tlc_source(MODELS, record.tla)
        check_standalone(record.tla, source)
        self.assertIn(b"ByteLimit = 16777216", source.config)
        self.assertIn(b"LineLimit = 65536", source.config)
        self.assertIn(b"ExpectedAcceptance", source.config)

    def test_document_open_model_accounts_for_final_line(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "document-text-budget")
        source = read_tlc_source(MODELS, record.tla)
        self.assertIn(b"p.n[1] < LineLimit", source.spec)
        self.assertIn(b"p.n[1] + 1 <= LineLimit", source.spec)

    def test_document_save_model_includes_serialized_newline_bytes(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "document-text-budget")
        source = read_tlc_source(MODELS, record.tla)
        self.assertIn(b"Separators(lines)", source.spec)
        self.assertIn(b"ByteLimit - sep - a", source.spec)

    def test_document_edit_model_uses_real_line_and_byte_remainders(self):
        record = next(r for r in read_config(CONFIG) if r.case.name == "document-text-budget")
        source = read_tlc_source(MODELS, record.tla)
        self.assertIn(b"ByteLimit - retained", source.spec)
        self.assertIn(b"LineLimit - retained", source.spec)
        self.assertIn(b"EffectiveLines", source.spec)

    def test_document_guard_arithmetic_matches_unbounded_reference(self):
        self.assertEqual(document_fixture_results(), 405)

    def test_three_checks_partition_into_adapter_safe_opt_in_groups(self):
        checks = read_config(CONFIG)
        self.assertEqual(len(checks), 3)
        focus = {r.case.name for r in checks if r.tla.spec == "MonolithFocus.tla"}
        document = {r.case.name for r in checks if r.tla.spec == "MonolithDocument.tla"}
        self.assertEqual(focus, {"focus-single-window", "focus-window-handoff"})
        self.assertEqual(document, {"document-text-budget"})
        self.assertEqual({r.tla.options.timeout for r in checks}, {30})

    def test_recorded_preflight_matches_the_exact_reviewed_configuration(self):
        evidence = json.loads((MODELS / "preflight.json").read_bytes())
        self.assertEqual(evidence["config_sha256"], sha256(CONFIG.read_bytes()).hexdigest())
        expected = {r.case.name for r in read_config(CONFIG)}
        results = {r["check"]: r for r in evidence["results"]}
        self.assertEqual(set(results), expected)
        for result in results.values():
            self.assertEqual(result["target"], "DanielMellen-University/MONOLITH")
            self.assertEqual(result["outcome"], "skipped")
            self.assertEqual(result["scope"], "not_run")
            self.assertIsNone(result["counterexample"])
            self.assertEqual(result["observed_steps"], 0)
            self.assertIn("TLC unavailable", result["reason"])
            self.assertNotIn("tlc", result["tool_versions"])
