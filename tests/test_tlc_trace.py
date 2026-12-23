import unittest

from refutal.jsonio import InputError
from refutal.tlc_frames import TlcFrame
from refutal.tlc_trace import TraceEnd, decode_trace


def state(n: int, value: int) -> TlcFrame:
    return TlcFrame(2217, 4, f"{n}: <Step>\n/\\ x = {value}\n/\\ ready = TRUE")


class TlcTraceTests(unittest.TestCase):
    def test_initial_map_then_changes_without_repeating_unchanged_values(self):
        trace = decode_trace((state(1, 0), state(2, 1), state(3, 1)))
        self.assertEqual(trace.deltas(), [
            {"index": 0, "action": "<Step>", "changed": {"ready": "TRUE", "x": "0"}},
            {"index": 1, "action": "<Step>", "changed": {"x": "1"}},
            {"index": 2, "action": "<Step>", "changed": {}},
        ])

    def test_liveness_lasso_and_stuttering_markers(self):
        for ending, expected in (
            (TlcFrame(2122, 4, "1: Back to state: <Next>"), TraceEnd("loop", 0)),
            (TlcFrame(2218, 4, "3: Stuttering"), TraceEnd("stutter", 1)),
        ):
            with self.subTest(ending=ending):
                self.assertEqual(decode_trace((state(1, 0), state(2, 1), ending)).end, expected)

    def test_refuses_inconsistent_states_and_bad_endings(self):
        first = state(1, 0)
        for frames in ((), (first, state(3, 3)), (first, TlcFrame(2217, 4, "2: <Step>\nx = 1")),
                       (first, TlcFrame(2122, 4, "2: Back to state")),
                       (first, TlcFrame(2218, 4, "2: Stuttering"), state(2, 1))):
            with self.subTest(frames=frames), self.assertRaises(InputError):
                decode_trace(frames)
