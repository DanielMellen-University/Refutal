import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_cli import invoke

PY_CRASH = b'''import sys
data = open(sys.argv[1], "rb").read()
if b"BUG!" in data:
    raise SystemExit(1)
'''


def config_for(root):
    (root / "h.py").write_bytes(PY_CRASH)
    digest = hashlib.sha256(PY_CRASH).hexdigest()
    path = root / "refutal.toml"
    path.write_text(
        'version = 1\n[[targets]]\nname = "demo"\nrepo = "DanielMellen-University/Refutal"\n'
        '[[checks]]\nname = "py-crash"\ntarget = "demo"\nadapter = "fuzz"\n'
        f'[checks.fuzz]\nsource = "h.py"\nsha256 = "{digest}"\nlanguage = "python"\nseed = 1\ntime_budget = 5\n',
        encoding="utf-8",
    )
    return path


class FuzzCliTests(unittest.TestCase):
    def test_fuzz_check_requires_explicit_opt_in(self):
        with TemporaryDirectory() as tmp:
            config = config_for(Path(tmp))
            listed = invoke("list", "--config", config, "--json")
            skipped = invoke("run", "--config", config, "--json", "--strict")
        self.assertEqual(listed.returncode, 0, listed.stderr)
        self.assertEqual(json.loads(listed.stdout)["checks"][0]["adapter"], "fuzz")
        self.assertEqual(skipped.returncode, 0, skipped.stderr)
        result, = json.loads(skipped.stdout)["results"]
        self.assertEqual(result["outcome"], "skipped")
        self.assertIn("--allow-fuzz", result["reason"])

    def test_allowed_fuzz_run_writes_witness_and_replay_confirms_it(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = config_for(root)
            witness = root / "fuzz-witness.json"
            failed = invoke("run", "--config", config, "--allow-fuzz", "--strict", "--json", "--witness", witness)
            self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
            result, = json.loads(failed.stdout)["results"]
            self.assertEqual(result["outcome"], "counterexample")
            self.assertEqual(result["scope"], "fuzz_campaign")
            self.assertIn("seed 1", result["reason"])
            record = json.loads(witness.read_text(encoding="utf-8"))
            self.assertEqual(record["kind"], "fuzz")
            replayed = invoke("replay", witness, "--json")
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            replay_result, = json.loads(replayed.stdout)["results"]
            self.assertEqual(replay_result["status"], "fail")
            self.assertEqual(replay_result["violation"], result["counterexample"])

    def test_warn_only_rejects_fuzz_opt_in(self):
        with TemporaryDirectory() as tmp:
            config = config_for(Path(tmp))
            result = invoke("run", "--config", config, "--warn-only", "--allow-fuzz")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--warn-only", result.stderr)
