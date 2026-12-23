from copy import deepcopy
import unittest

from refutal.jsonio import InputError
from refutal.runner import Result, Violation
from refutal.tlc_run import TlcRecord
from refutal.tlc_trace import decode_trace
from refutal.tlc_verdict import TlcFailure
from refutal.tlc_witness import build_tlc_witness, replay_tlc, restore_states

from test_tlc_source import model_for
from test_tlc_trace import state


class TlcWitnessTests(unittest.TestCase):
    def setUp(self):
        model = model_for(b"spec", b"config")
        trace = decode_trace((state(1, 0), state(2, 1)))
        failure = TlcFailure("invariant", "Safe", trace)
        self.result = Result("toy", "fail", 2, Violation(1, "Safe", "TLC reported: invariant counterexample in the configured model"))
        record = TlcRecord(self.result, failure, "a" * 64, "TLC2 fixture")
        self.witness = build_tlc_witness(model, record)

    def test_round_trip_reconstructs_state_changes_without_a_solver(self):
        self.assertEqual(restore_states(self.witness["states"]),
                         [{"ready": "TRUE", "x": "0"}, {"ready": "TRUE", "x": "1"}])
        self.assertEqual(replay_tlc(self.witness), self.result)

    def test_replay_rejects_corrupt_metadata_and_noncanonical_deltas(self):
        updates = [
            {"terminal": {"kind": "loop", "index": 0}}, {"version": True},
            {"model": {**self.witness["model"], "jar_sha256": "missing"}},
            {"violation": {**self.witness["violation"], "step": 7}},
            {"states": [*self.witness["states"][:1], {"index": 1, "action": "Next", "changed": {"x": "0"}}]},
            {"states": [*self.witness["states"][:1], {"index": 1, "action": "Next", "changed": {"z": "new"}}]},
        ]
        for update in updates:
            with self.subTest(update=update), self.assertRaises(InputError):
                replay_tlc({**self.witness, **update})

    def test_liveness_requires_loop_or_stutter_reference(self):
        witness = deepcopy(self.witness)
        witness["classification"] = "liveness"
        witness["violation"]["detail"] = "TLC reported: liveness counterexample in the configured model"
        with self.assertRaisesRegex(InputError, "loop or stutter"):
            replay_tlc(witness)
        witness["terminal"] = {"kind": "stutter", "index": 1}
        self.assertEqual(replay_tlc(witness).violation.step, 1)

    def test_replay_rejects_unpaired_surrogates_without_transport_failure(self):
        for field in ("case", "action", "changed"):
            raw = deepcopy(self.witness)
            if field == "case":
                raw["case"] = chr(0xD800)
            elif field == "action":
                raw["states"][0]["action"] = chr(0xD800)
            else:
                raw["states"][0]["changed"]["x"] = chr(0xD800)
            with self.subTest(field=field), self.assertRaisesRegex(InputError, "invalid Unicode"):
                replay_tlc(raw)
