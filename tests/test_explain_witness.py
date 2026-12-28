import unittest

from refutal.explain_witness import event_rows, witness_header
from refutal.jsonio import InputError


def witness(kind=None, *, step=0):
    raw = {
        "version": 1, "case": "queue-bound",
        "violation": {"step": step, "invariant": "queue.bound", "detail": "Private source detail"},
    }
    if kind is not None:
        raw["kind"] = kind
    return raw


class WitnessTests(unittest.TestCase):
    def test_common_witness_schema_rejects_malformed_records(self):
        raw = witness("cbmc")
        self.assertEqual(witness_header(raw)[:2], ("cbmc", "queue-bound"))
        for bad in ({**raw, "version": True}, {**raw, "kind": []}, witness(step=True), witness(step=-1)):
            with self.subTest(bad=bad), self.assertRaises(InputError):
                witness_header(bad)
        for bad in ([], [{}] * 257, [None]):
            with self.subTest(bad=bad[:3]), self.assertRaises(InputError):
                event_rows(bad)

    def test_observed_trace_uses_metadata_not_literal_state(self):
        from refutal.explain_witness import observed
        from refutal.explanation import render

        raw = witness(step=1)
        raw["states"] = [{"size": "not for display"}, {"size": 12345}]
        self.assertEqual(render(observed(raw, raw["case"], raw["violation"])), (
            "Observed trace: queue-bound\n"
            "1. The trace recorded state 0 with 1 fields.\n"
            "2. The trace recorded state 1 with 1 fields.\n"
            "3. The check queue.bound failed at recorded step 1."
        ))
        with self.assertRaises(InputError):
            observed(raw, raw["case"], {**raw["violation"], "step": 0})
