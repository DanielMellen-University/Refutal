import copy
import json
import unittest

from refutal.invariants import parse_invariant
from refutal.jsonio import InputError
from refutal.runner import evaluate
from refutal.witness import build_witness, replay


class WitnessTests(unittest.TestCase):
    def setUp(self):
        states = [{"size": 1}, {"size": 0}, {"size": 2}]
        checks = (parse_invariant({"name": "no decrease", "field": "size", "rule": "nondecreasing"}),)
        self.result = evaluate("queue", checks, states)
        self.witness = build_witness(self.result, checks, states)

    def test_snapshot_is_self_contained_and_stops_at_first_failure(self):
        self.assertEqual(self.witness["states"], [{"size": 1}, {"size": 0}])
        self.assertEqual(replay(json.loads(json.dumps(self.witness))), self.result)

    def test_replay_refuses_inconsistent_witness(self):
        for mutate in (
            lambda witness: witness["states"].append({"size": 1}),
            lambda witness: witness["states"].pop(),
            lambda witness: witness["violation"].update(step=True),
            lambda witness: witness["violation"].update(detail="a different failure"),
        ):
            with self.subTest(mutate=mutate):
                raw = copy.deepcopy(self.witness)
                mutate(raw)
                with self.assertRaises(InputError):
                    replay(raw)
