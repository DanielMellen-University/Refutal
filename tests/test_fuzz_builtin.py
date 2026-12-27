import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_build import build_harness, prepare_environment
from refutal.fuzz_builtin import run_builtin
from refutal.fuzz_model import parse_fuzz_model
from refutal.fuzz_tools import select_tools

PY_CRASH = b'''import sys
data = open(sys.argv[1], "rb").read()
if b"BUG!" in data:
    raise SystemExit(1)
'''
PY_SAFE = b'''import sys
open(sys.argv[1], "rb").read()
'''


def run_python(source, seed=1, budget=5):
    model = parse_fuzz_model({"source": "h.py", "sha256": "d" * 64, "language": "python", "seed": seed})
    with TemporaryDirectory() as tmp:
        job = Path(tmp)
        env = prepare_environment(job, job, os.environ)
        built = build_harness(job, model, source, select_tools(model, job, os.environ), env)
        return run_builtin(job, built, env, source, seed, budget, model.max_len)


class FuzzBuiltinTests(unittest.TestCase):
    def test_finds_known_python_crash_from_source_dictionary(self):
        outcome = run_python(PY_CRASH)
        self.assertIsNotNone(outcome.crash)
        self.assertIn(b"BUG!", outcome.crash.data)
        self.assertEqual(outcome.crash.attempt.exit_code, 1)

    def test_same_seed_finds_same_input(self):
        first = run_python(PY_CRASH, seed=5)
        second = run_python(PY_CRASH, seed=5)
        self.assertEqual(first.crash.data, second.crash.data)
        self.assertEqual(first.executions, second.executions)

    def test_safe_harness_runs_until_budget(self):
        outcome = run_python(PY_SAFE, budget=1)
        self.assertIsNone(outcome.crash)
        self.assertGreater(outcome.executions, 0)
