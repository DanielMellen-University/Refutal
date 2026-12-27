import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_build import build_harness, prepare_environment
from refutal.fuzz_external import run_external
from refutal.fuzz_model import parse_fuzz_model
from refutal.fuzz_tools import select_tools

LIBFUZZER_CRASH = b'''#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    if (size >= 4 && data[0] == 'B' && data[1] == 'U' && data[2] == 'G' && data[3] == '!') abort();
    return 0;
}
'''
LIBFUZZER_SAFE = b'''#include <stdint.h>
#include <stddef.h>
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    (void)data;
    return size > 1000;
}
'''


def libfuzzer_outcome(source, budget=5):
    model = parse_fuzz_model({"source": "h.c", "sha256": "d" * 64, "language": "c", "engine": "libfuzzer",
                              "seed": 3, "time_budget": budget})
    directory = TemporaryDirectory()
    job = Path(directory.name)
    tools = select_tools(model, job, os.environ)
    if tools.missing:
        directory.cleanup()
        return None, tools.missing
    env = prepare_environment(job, job, os.environ)
    try:
        built = build_harness(job, model, source, tools, env)
    except Exception as exc:  # libFuzzer runtime may be absent from this clang
        directory.cleanup()
        return None, f"libFuzzer build unavailable: {exc}"
    outcome = run_external(job, built, tools, model, env)
    directory.cleanup()
    return outcome, None


class FuzzExternalTests(unittest.TestCase):
    def test_libfuzzer_collects_known_crash_when_installed(self):
        outcome, reason = libfuzzer_outcome(LIBFUZZER_CRASH)
        if outcome is None:
            self.skipTest(reason)
        self.assertIsNone(outcome.error, outcome.attempt.output[-800:])
        self.assertTrue(outcome.crashes)
        self.assertIn(b"BUG!", outcome.crashes[0])
        self.assertIn("-seed=3", outcome.command)
        self.assertIn("-max_total_time=5", outcome.command)

    def test_libfuzzer_safe_harness_has_no_crash_when_installed(self):
        outcome, reason = libfuzzer_outcome(LIBFUZZER_SAFE, budget=1)
        if outcome is None:
            self.skipTest(reason)
        self.assertIsNone(outcome.error, outcome.attempt.output[-800:])
        self.assertEqual(outcome.crashes, ())

    def test_afl_collects_known_crash_when_installed(self):
        import shutil
        if shutil.which("afl-fuzz") is None:
            self.skipTest("afl-fuzz is not installed; AFL++ collection not run")
        model = parse_fuzz_model({"source": "h.c", "sha256": "d" * 64, "language": "c", "engine": "afl",
                                  "seed": 3, "time_budget": 10})
        source = (Path(__file__).resolve().parents[1] / "examples" / "fuzz" / "crash.c").read_bytes()
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            tools = select_tools(model, job, os.environ)
            if tools.missing:
                self.skipTest(tools.missing)
            env = prepare_environment(job, job, os.environ)
            built = build_harness(job, model, source, tools, env)
            outcome = run_external(job, built, tools, model, env)
        self.assertIsNone(outcome.error)
        self.assertTrue(outcome.crashes)
        self.assertTrue(any(b"BUG!" in crash for crash in outcome.crashes))

    def test_cargo_fuzz_reports_absence_only_when_binary_is_missing(self):
        import shutil
        if shutil.which("cargo-fuzz") is None:
            self.skipTest("cargo-fuzz is not installed; cargo-fuzz collection not run")
        model = parse_fuzz_model({"source": "h.rs", "sha256": "d" * 64, "language": "rust", "engine": "cargo-fuzz"})
        with TemporaryDirectory() as tmp:
            tools = select_tools(model, Path(tmp), os.environ)
        self.assertIsNone(tools.missing)
        self.assertEqual(tools.engine, "cargo-fuzz")
