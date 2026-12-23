from copy import deepcopy
import json
import unittest

from refutal.cbmc_counterexample import cbmc_counterexample
from refutal.cbmc_model import parse_cbmc_model
from refutal.cbmc_output import CbmcProperty
from refutal.cbmc_witness import build_cbmc_witness, cbmc_reason, replay_cbmc
from refutal.jsonio import InputError
from test_cbmc_trace import PROPERTY, TRACE


def captured():
    model = parse_cbmc_model({"source": "harness.c", "sha256": "a" * 64, "unwind": 9})
    found = cbmc_counterexample("bounded", model.source, CbmcProperty(
        PROPERTY, "failure", "FAILURE", None, TRACE,
    ), cbmc_reason(9))
    return found, build_cbmc_witness(model, "CBMC 6.0", found)


class CbmcWitnessTests(unittest.TestCase):
    def test_round_trips_without_host_or_source_files(self):
        found, record = captured()
        self.assertEqual(replay_cbmc(json.loads(json.dumps(record))), found.result)
        self.assertEqual(record["inputs"][0]["values"][0]["data"], "3")
        self.assertEqual(record["trace"][-1]["sourceLocation"]["line"], 7)
        self.assertEqual(record["model"]["sha256"], "a" * 64)

    def test_rejects_inconsistent_inputs_steps_and_location(self):
        _, original = captured()
        for field, value in (
            ("inputs", []), ("trace", original["trace"] + [{"stepType": "function-return"}]),
            ("violation", {**original["violation"], "step": 99}), ("version", True),
        ):
            forged = {**original, field: value}
            with self.subTest(field=field), self.assertRaises(InputError):
                replay_cbmc(forged)
        forged = deepcopy(original)
        forged["trace"][-1]["sourceLocation"]["line"] = 3
        with self.assertRaisesRegex(InputError, "does not reproduce"):
            replay_cbmc(forged)
