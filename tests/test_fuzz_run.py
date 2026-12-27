import base64
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_run import run_fuzz
from refutal.fuzz_model import parse_fuzz_model

PY_CRASH = b'''import sys
data = open(sys.argv[1], "rb").read()
if b"BUG!" in data:
    raise SystemExit(1)
'''
PY_SAFE = b"import sys\nopen(sys.argv[1], 'rb').read()\n"


def setup(root, source, **extra):
    (root / "h.py").write_bytes(source)
    raw = {"source": "h.py", "sha256": hashlib.sha256(source).hexdigest(), "language": "python", **extra}
    return root / "refutal.toml", parse_fuzz_model(raw)


class FuzzRunTests(unittest.TestCase):
    def test_pipeline_finds_minimizes_and_stores_counterexample(self):
        with TemporaryDirectory() as tmp:
            config, model = setup(Path(tmp), PY_CRASH, seed=2)
            record = run_fuzz(config, "py-crash", model, __import__("os").environ, collect_witness=True)
        self.assertEqual(record.result.status, "fail", record.result)
        self.assertEqual(record.engine, "builtin")
        witness = record.witness
        self.assertEqual(base64.b64decode(witness["input_b64"]), b"BUG!")
        self.assertLessEqual(len(base64.b64decode(witness["input_b64"])), len(base64.b64decode(witness["original_b64"])))
        self.assertEqual(witness["minimized"], len(base64.b64decode(witness["input_b64"])) < len(base64.b64decode(witness["original_b64"])))
        self.assertEqual(witness["minimizer"], "delta")
        self.assertEqual(witness["failure"], "exit code 1")
        self.assertEqual(witness["seed"], 2)
        self.assertEqual(witness["replay_command"], ["{binary}", "{input}"])

    def test_safe_harness_passes_without_witness(self):
        with TemporaryDirectory() as tmp:
            config, model = setup(Path(tmp), PY_SAFE, time_budget=1)
            record = run_fuzz(config, "py-safe", model, __import__("os").environ, collect_witness=True)
        self.assertEqual(record.result.status, "pass", record.result)
        self.assertIsNone(record.witness)
        self.assertIn("not a proof", record.result.reason)

    def test_changed_pin_is_an_error(self):
        with TemporaryDirectory() as tmp:
            config, model = setup(Path(tmp), PY_SAFE)
            (Path(tmp) / "h.py").write_bytes(PY_SAFE + b"# changed\n")
            record = run_fuzz(config, "py", model, __import__("os").environ, collect_witness=False)
        self.assertEqual(record.result.status, "error")
        self.assertIn("SHA-256", record.result.reason)

    def test_missing_requested_engine_skips_with_reason(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "h.rs").write_bytes(b"fn main() {}\n")
            model = parse_fuzz_model({"source": "h.rs", "sha256": hashlib.sha256(b"fn main() {}\n").hexdigest(),
                                      "language": "rust", "engine": "cargo-fuzz"})
            record = run_fuzz(Path(tmp) / "refutal.toml", "rs", model, {"PATH": ""}, collect_witness=False)
        self.assertEqual(record.result.status, "skip")
        self.assertIn("cargo-fuzz", record.result.reason)
