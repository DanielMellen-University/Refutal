import base64
from dataclasses import replace
import copy
import hashlib
import unittest

from refutal.fuzz_model import parse_fuzz_model
from refutal.fuzz_witness import FuzzCounterexample, build_fuzz_witness, parse_fuzz_witness
from refutal.jsonio import InputError

SOURCE = b"harness source\n"


def sample():
    model = parse_fuzz_model({"source": "h.py", "sha256": hashlib.sha256(SOURCE).hexdigest(), "language": "python", "seed": 4})
    return FuzzCounterexample("crash", model, "builtin", SOURCE, b"BUG!", b"xxBUG!yy", "delta", "exit code 1",
                              ("/tmp/job/python3", "harness.py", "input.bin"), 2)


class FuzzWitnessTests(unittest.TestCase):
    def test_round_trip_keeps_input_command_and_metadata(self):
        record = build_fuzz_witness(sample())
        self.assertEqual(record["kind"], "fuzz")
        self.assertEqual(base64.b64decode(record["input_b64"]), b"BUG!")
        self.assertTrue(record["minimized"])
        self.assertEqual(record["fuzz_command"][0], "python3")
        self.assertEqual(record["replay_command"], ["{binary}", "{input}"])
        self.assertEqual((record["seed"], record["time_budget"]), (4, 5))
        found, _ = parse_fuzz_witness(record)
        expected = replace(sample(), model=replace(sample().model, engine="builtin"), fuzz_command=("python3", "harness.py", "input.bin"))
        self.assertEqual(found, expected)

    def test_tampering_is_rejected(self):
        record = build_fuzz_witness(sample())
        changes = [
            {"input_b64": base64.b64encode(b"BUG?").decode()},
            {"input_sha256": "0" * 64},
            {"minimized": False},
            {"source_b64": base64.b64encode(b"other").decode()},
            {"replay_command": ["sh", "-c", "x"]},
            {"engine": "auto"},
            {"extra": 1},
            {"failure": ""},
            {"executions": -1},
        ]
        for change in changes:
            bad = copy.deepcopy(record)
            bad.update(change)
            with self.assertRaises(InputError, msg=change):
                parse_fuzz_witness(bad)
        bad = copy.deepcopy(record)
        bad["violation"]["detail"] = "changed"
        with self.assertRaises(InputError):
            parse_fuzz_witness(bad)
