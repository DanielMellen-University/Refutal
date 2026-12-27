import base64
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal import fuzz_run
from refutal.fuzz_exec import Attempt
from refutal.fuzz_model import parse_fuzz_model
from refutal.fuzz_tools import FuzzTools

SOURCE = b"mock harness\n"


def fake_libfuzzer(argv, cwd, env, timeout=10.0, stdin_bytes=None):
    args = list(argv[1:])
    if "-fsanitize=fuzzer,address" in args:
        Path(cwd, argv[-2]).write_bytes(b"binary")
        return Attempt(0, False, "")
    if "-help=1" in args:
        return Attempt(0, False, "")
    if "-minimize_crash=1" in args:
        target = next(a.split("=", 1)[1] for a in args if a.startswith("-exact_artifact_path="))
        Path(cwd, target).write_bytes(b"FUZ")
        return Attempt(77, False, "deadly signal")
    if "-runs=1" in args or (args and not args[-1] == "corpus" and Path(cwd, args[-1]).is_file()):
        inputs = [args[-1]]
    else:
        inputs = []
    if inputs:
        data = Path(cwd, inputs[-1]).read_bytes()
        return Attempt(77, False, "deadly signal") if b"FUZ" in data else Attempt(0, False, "")
    folder = Path(cwd, "artifacts")
    folder.mkdir(exist_ok=True)
    (folder / "crash-mock").write_bytes(b"qqFUZzz")
    return Attempt(77, False, "deadly signal")


class FuzzMockRunnerTests(unittest.TestCase):
    def test_libfuzzer_pipeline_with_mock_runner(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "h.c").write_bytes(SOURCE)
            model = parse_fuzz_model({"source": "h.c", "sha256": hashlib.sha256(SOURCE).hexdigest(),
                                      "language": "c", "engine": "libfuzzer", "seed": 8, "time_budget": 4})
            tools = FuzzTools("libfuzzer", compiler=Path("/mock/clang"))
            with patch.object(fuzz_run, "select_tools", return_value=tools), \
                    patch("refutal.fuzz_build.run_attempt", side_effect=fake_libfuzzer), \
                    patch("refutal.fuzz_external.run_attempt", side_effect=fake_libfuzzer), \
                    patch("refutal.fuzz_reduce.run_attempt", side_effect=fake_libfuzzer), \
                    patch("refutal.fuzz_run.run_attempt", side_effect=fake_libfuzzer):
                record = fuzz_run.run_fuzz(root / "refutal.toml", "mock", model, os.environ, collect_witness=True)
        self.assertEqual(record.result.status, "fail", record.result)
        witness = record.witness
        self.assertEqual(witness["engine"], "libfuzzer")
        self.assertEqual(base64.b64decode(witness["original_b64"]), b"qqFUZzz")
        self.assertEqual(base64.b64decode(witness["input_b64"]), b"FUZ")
        self.assertEqual(witness["minimizer"], "libfuzzer -minimize_crash=1")
        self.assertEqual(witness["seed"], 8)
        self.assertEqual(witness["replay_command"], ["{binary}", "-runs=1", "{input}"])

    def test_mock_libfuzzer_without_artifacts_passes(self):
        def clean(argv, cwd, env, timeout=10.0, stdin_bytes=None):
            if "-fsanitize=fuzzer,address" in argv:
                Path(cwd, argv[-2]).write_bytes(b"binary")
            return Attempt(0, False, "")

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "h.c").write_bytes(SOURCE)
            model = parse_fuzz_model({"source": "h.c", "sha256": hashlib.sha256(SOURCE).hexdigest(),
                                      "language": "c", "engine": "libfuzzer", "time_budget": 1})
            with patch.object(fuzz_run, "select_tools", return_value=FuzzTools("libfuzzer", compiler=Path("/mock/clang"))), \
                    patch("refutal.fuzz_build.run_attempt", side_effect=clean), \
                    patch("refutal.fuzz_external.run_attempt", side_effect=clean):
                record = fuzz_run.run_fuzz(root / "refutal.toml", "mock", model, os.environ, collect_witness=True)
        self.assertEqual(record.result.status, "pass", record.result)
        self.assertIsNone(record.witness)
