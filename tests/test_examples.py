import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "queue"


def verify(*args):
    return subprocess.run([sys.executable, "-m", "refutal", *map(str, args)], capture_output=True, text=True, check=False)


class ExampleTests(unittest.TestCase):
    def test_portfolio_demo_covers_pass_failure_and_standalone_replay(self):
        with TemporaryDirectory() as tmp:
            witness = Path(tmp) / "witness.json"
            passed = verify("check", EXAMPLES / "safe.json", "--strict", "--json")
            failed = verify("check", EXAMPLES / "violation.json", "--strict", "--json", "--witness", witness)
            replayed = verify("replay", witness, "--json")
            exported = json.loads(witness.read_text(encoding="utf-8"))
        self.assertEqual(passed.returncode, 0, passed.stderr)
        self.assertEqual(json.loads(passed.stdout)["results"][0]["status"], "pass")
        self.assertEqual(failed.returncode, 1, failed.stderr)
        self.assertEqual(replayed.returncode, 0, replayed.stderr)
        self.assertEqual(json.loads(failed.stdout), json.loads(replayed.stdout))
        self.assertEqual(exported["violation"]["step"], 2)
        self.assertEqual(len(exported["states"]), 3)

    def test_default_toml_config_has_fully_local_positive_and_negative_cases(self):
        config = EXAMPLES.parents[1] / "refutal.toml"
        result = verify("run", "--config", config, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(result.stdout)["results"]
        self.assertEqual([row["check"] for row in rows], ["queue-safe", "queue-counterexample"])
        self.assertEqual([row["outcome"] for row in rows], ["proved", "counterexample"])
