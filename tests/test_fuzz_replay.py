import base64
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_replay import replay_fuzz
from refutal.fuzz_run import run_fuzz
from refutal.fuzz_model import parse_fuzz_model
from refutal.jsonio import InputError
from refutal.witness import replay

PY_CRASH = b'''import sys
data = open(sys.argv[1], "rb").read()
if b"BUG!" in data:
    raise SystemExit(1)
'''


def stored_witness():
    directory = TemporaryDirectory()
    root = Path(directory.name)
    (root / "h.py").write_bytes(PY_CRASH)
    model = parse_fuzz_model({"source": "h.py", "sha256": hashlib.sha256(PY_CRASH).hexdigest(), "language": "python"})
    record = run_fuzz(root / "refutal.toml", "py-crash", model, os.environ, collect_witness=True)
    directory.cleanup()
    return record


class FuzzReplayTests(unittest.TestCase):
    def test_replay_reruns_stored_input_and_confirms_failure(self):
        record = stored_witness()
        result = replay(json.loads(json.dumps(record.witness)))
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.name, "py-crash")
        self.assertEqual(result.violation, record.result.violation)

    def test_replay_rejects_input_that_no_longer_fails(self):
        witness = dict(stored_witness().witness)
        witness["input_b64"] = base64.b64encode(b"safe").decode()
        witness["input_sha256"] = hashlib.sha256(b"safe").hexdigest()
        witness["original_b64"] = base64.b64encode(b"safe").decode()
        witness["minimized"] = False
        with self.assertRaises(InputError) as caught:
            replay_fuzz(witness)
        self.assertIn("no longer reproduces", str(caught.exception))

    def test_replay_rejects_changed_failure_kind(self):
        witness = dict(stored_witness().witness)
        witness["failure"] = "exit code 9"
        witness["violation"] = dict(witness["violation"])
        witness["violation"]["detail"] = "builtin crash reproduced on replay: exit code 9"
        with self.assertRaises(InputError) as caught:
            replay_fuzz(witness)
        self.assertIn("does not match its stored failure", str(caught.exception))
