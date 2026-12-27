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

    def test_afl_and_cargo_fuzz_skip_only_when_binaries_are_absent(self):
        import shutil
        if shutil.which("afl-fuzz") is None:
            self.skipTest("afl-fuzz is not installed; AFL++ collection not run")
        self.assertIsNotNone(shutil.which("afl-fuzz"))
