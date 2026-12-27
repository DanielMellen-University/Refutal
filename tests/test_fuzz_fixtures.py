import base64
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.config import read_config
from refutal.fuzz_source import read_pinned_harness
from refutal.fuzz_tools import select_tools

from test_cli import invoke

FIXTURES = Path(__file__).resolve().parents[1] / "examples" / "fuzz"
CONFIG = FIXTURES / "refutal.toml"


def run_check(name, witness=None):
    args = ["run", "--config", CONFIG, "--check", name, "--allow-fuzz", "--strict", "--json"]
    if witness is not None:
        args += ["--witness", witness]
    return invoke(*args)


class FuzzFixtureTests(unittest.TestCase):
    def test_example_config_pins_every_harness(self):
        checks = read_config(CONFIG)
        self.assertEqual([c.case.name for c in checks],
                         ["python-crash", "python-safe", "c-crash", "c-libfuzzer-crash", "rust-crash"])
        for check in checks:
            self.assertTrue(read_pinned_harness(CONFIG, check.fuzz))

    def test_python_crash_fixture_stores_and_replays_counterexample(self):
        with TemporaryDirectory() as tmp:
            witness = Path(tmp) / "python.json"
            failed = run_check("python-crash", witness)
            self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
            record = json.loads(witness.read_text(encoding="utf-8"))
            self.assertIn(b"BUG!", base64.b64decode(record["input_b64"]))
            replayed = invoke("replay", witness, "--json")
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            self.assertEqual(json.loads(replayed.stdout)["results"][0]["status"], "fail")

    def test_python_safe_fixture_reports_no_crash(self):
        safe = run_check("python-safe")
        self.assertEqual(safe.returncode, 0, safe.stdout + safe.stderr)
        result, = json.loads(safe.stdout)["results"]
        self.assertEqual(result["outcome"], "proved")
        self.assertIn("not a proof", result["reason"])

    def _native(self, name, language, engine):
        check = next(c for c in read_config(CONFIG) if c.case.name == name)
        tools = select_tools(check.fuzz, FIXTURES, os.environ)
        if tools.missing:
            self.skipTest(tools.missing)
        with TemporaryDirectory() as tmp:
            witness = Path(tmp) / f"{name}.json"
            failed = run_check(name, witness)
            if engine == "libfuzzer" and failed.returncode == 0:
                result, = json.loads(failed.stdout)["results"]
                if result["outcome"] == "skipped":
                    self.skipTest(result["reason"])
            self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
            record = json.loads(witness.read_text(encoding="utf-8"))
            self.assertEqual(record["engine"], engine)
            self.assertEqual(record["language"], language)
            marker = b"FUZ" if engine == "libfuzzer" else b"BUG!"
            data = base64.b64decode(record["input_b64"])
            self.assertIn(marker, data)
            self.assertLessEqual(len(data), len(base64.b64decode(record["original_b64"])))
            replayed = invoke("replay", witness, "--json")
            self.assertEqual(replayed.returncode, 0, replayed.stdout + replayed.stderr)
            self.assertEqual(json.loads(replayed.stdout)["results"][0]["status"], "fail")
            return record

    def test_c_builtin_fixture_when_compiler_installed(self):
        self._native("c-crash", "c", "builtin")

    def test_c_libfuzzer_fixture_when_clang_installed(self):
        record = self._native("c-libfuzzer-crash", "c", "libfuzzer")
        if record is not None:
            self.assertIn("-seed=3", record["fuzz_command"])

    def test_rust_builtin_fixture_when_rustc_installed(self):
        self._native("rust-crash", "rust", "builtin")
