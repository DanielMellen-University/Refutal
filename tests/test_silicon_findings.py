"""Offline checks for the Silicon findings lane (RF-013)."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = ROOT / "findings" / "specs" / "silicon"
REPORT = ROOT / "findings" / "silicon.md"
PIN = "8a086280e902f0850cf5536b324b686189d775d4"

CHECKS = {
    "silicon-task-allocation": ("allocation_respects_capacity_and_first_free", 8),
    "allocation-reuse": ("allocation_reuses_retired_slot", 8),
    "silicon-task-retirement": ("retirement_only_clears_requested_live_worker", 1),
    "silicon-task-selection": ("selection_stays_live_and_skips_no_eligible_slot", 8),
}



# Exhaustive Python mirrors of the three Rust models. Corroboration
# only: not a Kani run, and no claim about the Silicon kernel binary.
# Slot 0 is the protected console task; workers are slots 1 to 3.

def mirror_allocate(live):
    for task_id in range(1, 4):
        if not live >> task_id & 1:
            return task_id, live | (1 << task_id)
    return None, live


def mirror_retire(live, task_id):
    if task_id == 0 or task_id >= 4 or not live >> task_id & 1:
        return False, live
    return True, live & ~(1 << task_id)


def mirror_pick(live, current):
    candidate = current
    while True:
        candidate = (candidate + 1) % 4
        if candidate == current or live >> candidate & 1:
            return candidate

class SiliconModelTests(unittest.TestCase):
    def test_mirror_allocation_capacity_and_first_free(self):
        cases = 0
        for live in range(16):
            if not live & 1:
                continue
            cases += 1
            chosen, after = mirror_allocate(live)
            vacancies = ~live & 0b1110
            if chosen is None:
                self.assertEqual(vacancies, 0)
                self.assertEqual(after, live)
            else:
                self.assertIn(chosen, range(1, 4))
                self.assertEqual(chosen, (vacancies & -vacancies).bit_length() - 1)
                self.assertEqual(after ^ live, 1 << chosen)
            self.assertTrue(after & 1)
            self.assertLessEqual(bin(after).count("1"), 4)
        self.assertEqual(cases, 8)

    def test_mirror_retirement_protects_console(self):
        cases = 0
        for live in range(16):
            if not live & 1:
                continue
            for task_id in range(64):
                cases += 1
                retired, after = mirror_retire(live, task_id)
                slot = (1 << task_id) if 1 <= task_id < 4 else 0
                self.assertEqual(retired, bool(live & slot))
                self.assertEqual(after, live & ~slot)
                self.assertTrue(after & 1)
        self.assertEqual(cases, 512)

    def test_mirror_selection_stays_live(self):
        cases = 0
        for live in range(16):
            if not live & 1:
                continue
            for current in range(4):
                if not live >> current & 1:
                    continue
                cases += 1
                picked = mirror_pick(live, current)
                self.assertTrue(live >> picked & 1)
                expected = current
                for distance in range(3, 0, -1):
                    candidate = (current + distance) % 4
                    if live >> candidate & 1:
                        expected = candidate
                self.assertEqual(picked, expected)
                self.assertEqual(picked == current, bin(live).count("1") == 1)
        self.assertEqual(cases, 20)

    def test_report_and_source_pin_agree(self):
        import json

        pin = json.loads((SPEC_DIR / "source-pin.json").read_text(encoding="utf-8"))
        self.assertEqual(pin["commit"], PIN)
        text = REPORT.read_text(encoding="utf-8")
        self.assertIn(f"https://github.com/DanielMellen-University/Silicon/tree/{PIN}", text)
        self.assertIn("read-only inspection", text)
        self.assertIn("Native verdict: not run.", text)
        self.assertIn("No property is reported as proved", text)

    def test_preflight_evidence_is_not_run(self):
        import hashlib
        import json

        evidence = json.loads((SPEC_DIR / "preflight.json").read_text(encoding="utf-8"))
        config = (SPEC_DIR / "refutal.toml").read_bytes()
        self.assertEqual(evidence["config_sha256"], hashlib.sha256(config).hexdigest())
        self.assertEqual(len(evidence["results"]), 3)
        for result in evidence["results"]:
            self.assertEqual(result["outcome"], "skipped")
            self.assertEqual(result["scope"], "not_run")

    def test_crlf_checkout_of_silicon_model_matches_lf_pin(self):
        import tempfile

        from refutal.config import read_config
        from refutal.kani_source import read_kani_source

        config = SPEC_DIR / "refutal.toml"
        check = read_config(config)[0]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = (SPEC_DIR / check.kani.source).read_bytes().replace(b"\n", b"\r\n")
            (root / check.kani.source).write_bytes(data)
            source = read_kani_source(root / "refutal.toml", check.kani)
            self.assertNotIn("\r\n", source)
            self.assertEqual(source, (SPEC_DIR / check.kani.source).read_text(encoding="utf-8"))

    def test_mirror_allocation_reuse_after_retirement(self):
        for live in range(16):
            if not live & 1:
                continue
            first, after_first = mirror_allocate(live)
            if first is None:
                continue
            retired, after_retire = mirror_retire(after_first, first)
            self.assertTrue(retired)
            self.assertEqual(after_retire, live)
            second, after_second = mirror_allocate(after_retire)
            self.assertEqual(second, first)
            self.assertEqual(after_second, after_first)
            self.assertTrue(after_second & 1)
            self.assertLessEqual(bin(after_second).count("1"), 4)

    def test_adapter_accepts_the_pinned_harnesses(self):
        from refutal.config import read_config
        from refutal.kani_discovery import discover_harnesses
        from refutal.kani_source import read_kani_source

        config = SPEC_DIR / "refutal.toml"
        checks = read_config(config)
        self.assertEqual([check.case.name for check in checks],
                         [name for name in CHECKS if name.startswith("silicon-")])
        for check in checks:
            with self.subTest(check=check.case.name):
                harness, unwind = CHECKS[check.case.name]
                self.assertEqual(check.target, "DanielMellen-University/Silicon")
                self.assertEqual(check.case.adapter, "kani")
                self.assertEqual(check.kani.options.unwind, unwind)
                source = read_kani_source(config, check.kani)
                self.assertIn(harness, discover_harnesses(source))
                if check.case.name == "silicon-task-allocation":
                    self.assertIn("allocation_reuses_retired_slot",
                                  discover_harnesses(source))
                self.assertIn("kani::any()", source)
