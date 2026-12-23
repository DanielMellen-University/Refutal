import unittest

from refutal.cbmc_trace import normalize_trace, trace_inputs
from refutal.jsonio import InputError

PROPERTY = "main.assertion.1"
TRACE = [
    {"stepType": "assignment", "lhs": "sample", "value": {"name": "integer", "data": "3"}},
    {"stepType": "input", "inputID": "sample", "values": [{"name": "integer", "data": "3"}]},
    {"stepType": "failure", "property": PROPERTY, "reason": "bounded sample must be below three",
     "sourceLocation": {"file": "model.c", "line": "7", "function": "main"}},
    {"stepType": "function-return"},
]


class CbmcTraceTests(unittest.TestCase):
    def test_preserves_input_and_terminal_failure_with_model_location(self):
        steps = normalize_trace(TRACE, "examples/fail.c", PROPERTY)
        self.assertEqual(len(steps), 3)
        self.assertEqual(trace_inputs(steps), [{"step": 1, "id": "sample", "values": [{"name": "integer", "data": "3"}]}])
        self.assertEqual(steps[2]["sourceLocation"], {"file": "examples/fail.c", "line": 7, "function": "main"})
        self.assertEqual(normalize_trace(list(steps), "examples/fail.c", PROPERTY), steps)

    def test_rejects_missing_terminal_or_malformed_input(self):
        bad_inputs = [TRACE[:2], [{"stepType": "input", "inputID": "s", "values": []}, TRACE[2]], [False]]
        for raw in bad_inputs:
            with self.subTest(raw=raw), self.assertRaises(InputError):
                normalize_trace(raw, "examples/fail.c", PROPERTY)

    def test_keeps_loop_head_events_in_input_order(self):
        event = {"stepType": "loop-head", "thread": 0, "sourceLocation": {"file": "model.c", "line": "4"}}
        steps = normalize_trace([event, event, *TRACE], "harness.c", PROPERTY)
        self.assertEqual([step["stepType"] for step in steps[:2]], ["loop-head", "loop-head"])
        self.assertEqual(trace_inputs(steps)[0]["step"], 3)
