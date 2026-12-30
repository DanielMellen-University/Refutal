"""Portable checks for the standalone RF-011 report and models."""

import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory, mkdtemp
import time
import unittest

from refutal.cbmc_source import read_pinned_source
from refutal.config import read_config

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "findings" / "specs" / "relic"
CONFIG = SPEC / "refutal.toml"
REPORT = ROOT / "findings" / "relic.md"



def remove_tree_with_retry(path, attempts=10, delay=0.2, rmtree=shutil.rmtree, sleep=time.sleep):
    """Remove a temp tree, retrying briefly on transient locks.

    On Windows a just-executed binary can stay locked for a moment
    (antivirus scan, indexer, lingering compiler child), so the first
    rmtree can fail with WinError 145 (directory not empty) even though
    every process the test started has exited. Retry for a bounded
    window, then let the last error surface: a tree that still cannot
    be removed after the retries is a real failure, not hidden.
    """
    for attempt in range(attempts):
        try:
            rmtree(path)
            return
        except OSError:
            if attempt == attempts - 1:
                raise
            sleep(delay)


class RemoveTreeWithRetryTests(unittest.TestCase):

    def test_transient_lock_is_retried_until_removal_succeeds(self) -> None:
        calls = []

        def flaky_rmtree(path):
            calls.append(path)
            if len(calls) < 3:
                raise OSError(145, "The directory is not empty")

        remove_tree_with_retry(
            "unused", attempts=5, delay=0, rmtree=flaky_rmtree, sleep=lambda _: None
        )
        self.assertEqual(len(calls), 3)

    def test_persistent_lock_still_raises_after_retries(self) -> None:
        calls = []

        def locked_rmtree(path):
            calls.append(path)
            raise OSError(145, "The directory is not empty")

        with self.assertRaises(OSError):
            remove_tree_with_retry(
                "unused", attempts=3, delay=0, rmtree=locked_rmtree, sleep=lambda _: None
            )
        self.assertEqual(len(calls), 3)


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

    def test_crlf_checkout_still_matches_the_relic_pin(self) -> None:
        # Windows checkouts may rewrite the model with CRLF endings; the
        # reviewed pin is over LF bytes, so the normalized fallback in
        # read_pinned_source must still match it.
        item = read_config(CONFIG)[0]
        data = read_pinned_source(CONFIG, item.cbmc)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "integer_model.c").write_bytes(data.replace(b"\n", b"\r\n"))
            self.assertEqual(read_pinned_source(root / "refutal.toml", item.cbmc), data)

    def test_runtime_manifest_pins_nine_runtime_files(self) -> None:
        manifest = json.loads((SPEC / "runtime.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["target"], "DanielMellen-University/Relic")
        self.assertEqual(manifest["commit"], "2c82070d294022c2e77a7d35751849166bd7e568")
        paths = [entry["path"] for entry in manifest["runtime"]]
        self.assertEqual(len(paths), 9)
        self.assertEqual(len(set(paths)), 9)
        for entry in manifest["runtime"]:
            self.assertTrue(entry["path"].startswith("runtime/c/"))
            self.assertIsNotNone(re.fullmatch(r"[0-9a-f]{40}", entry["git_blob"]))

    def test_model_compiles_and_fixture_examples_pass_natively(self) -> None:
        compiler = shutil.which("cc") or shutil.which("gcc")
        if compiler is None:
            self.skipTest("no C compiler on PATH")
        # Not TemporaryDirectory: on Windows the just-run binary can be
        # briefly locked after exit, and a single-shot cleanup then fails
        # with WinError 145. remove_tree_with_retry bounds that window.
        directory = mkdtemp()
        try:
            exe = Path(directory) / "relic_model"
            build = subprocess.run(
                [compiler, "-std=c11", "-Wall", "-Wextra",
                 "-DREFUTAL_NATIVE_FIXTURE=1", "-o", str(exe),
                 str(SPEC / "integer_model.c")],
                capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
        finally:
            remove_tree_with_retry(directory)

    def test_report_names_target_scope_and_manifest(self) -> None:
        report = REPORT.read_text(encoding="utf-8")
        self.assertIn("2c82070d294022c2e77a7d35751849166bd7e568", report)
        self.assertIn("specs/relic/runtime.json", report)
        self.assertIn("would not prove the full runtime", report)
        self.assertIn("not run", report.lower())

    def test_model_helpers_and_license_are_present(self) -> None:
        model = (SPEC / "integer_model.c").read_text(encoding="utf-8")
        for helper in ("add_ovf", "sub_ovf", "mul_ovf"):
            self.assertIn(f"static int {helper}(", model)
        license_text = (SPEC / "RELIC-LICENSE.txt").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2026 Daniel Mellen", license_text)
        self.assertEqual(
            hashlib.sha256(model.encode("utf-8")).hexdigest(),
            read_config(CONFIG)[0].cbmc.sha256,
        )

    def test_config_bounds_are_the_reviewed_ones(self) -> None:
        options = read_config(CONFIG)[0].cbmc.options
        self.assertEqual(options.unwind, 8)
        self.assertEqual(options.timeout, 30)
        self.assertEqual(options.checks, ("overflow", "assertions"))

    def test_model_default_entry_is_a_symbolic_cbmc_harness(self) -> None:
        # The default main is what CBMC runs: nondeterministic operands
        # against independent predicates, not the fixture tables. The
        # tables exist only behind the native-fixture define.
        model = (SPEC / "integer_model.c").read_text(encoding="utf-8")
        self.assertIn("long long nondet_long_long(void);", model)
        self.assertIn("__CPROVER_assert", model)
        for predicate in ("add_overflows", "sub_overflows", "mul_overflows"):
            self.assertIn(f"static int {predicate}(", model)
        self.assertIn("#ifdef REFUTAL_NATIVE_FIXTURE", model)

    def test_overflow_predicates_do_not_wrap_unsigned(self) -> None:
        # The configured CBMC checks include unsigned overflow, so the
        # reference predicates must not wrap unsigned arithmetic on
        # valid inputs such as add(-1, -1) or sub(0, 1). They compare
        # magnitudes against the result limit instead, and those two
        # cases are native fixtures.
        model = (SPEC / "integer_model.c").read_text(encoding="utf-8")
        self.assertNotIn("(unsigned long long)x + (unsigned long long)y", model)
        self.assertNotIn("(unsigned long long)x - (unsigned long long)y", model)
        self.assertIn("magnitudes_exceed", model)
        self.assertIn("{ -1, -1, -2, 0 }", model)
        self.assertIn("{ 0, 1, -1, 0 }", model)
        report = REPORT.read_text(encoding="utf-8")
        self.assertNotIn("unsigned wraparound", report)
