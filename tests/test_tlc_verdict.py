import unittest

from refutal.jsonio import InputError
from refutal.tlc_frames import TlcFrame
from refutal.tlc_verdict import classify_tlc

from test_tlc_trace import state


MODE = TlcFrame(2187, 0, "Running breadth-first search model checking")
FINISH = TlcFrame(2186, 0, "Finished")
SUCCESS = TlcFrame(2193, 0, "Model checking completed. No error has been found.")
STATS = TlcFrame(2199, 0, "1,001 states generated, 1,000 distinct states found, 0 states left on queue.")


class VerdictTests(unittest.TestCase):
    def test_success_requires_complete_nonempty_exploration(self):
        self.assertEqual(classify_tlc((MODE, SUCCESS, STATS, FINISH), 0).explored, 1000)
        for summary in ("0 states generated, 0 distinct states found, 0 states left on queue.",
                        "9 states generated, 8 distinct states found, 1 states left on queue.",
                        "8 states generated, 9 distinct states found, 0 states left on queue."):
            with self.subTest(summary=summary), self.assertRaises(InputError):
                classify_tlc((MODE, SUCCESS, TlcFrame(2199, 0, summary), FINISH), 0)

    def test_initial_violation_embeds_state_in_the_error(self):
        violation = TlcFrame(2107, 1, "Invariant Safe is violated by the initial state:\nx = 0")
        status = classify_tlc((MODE, violation, FINISH), 12)
        self.assertEqual((status.failure.kind, status.failure.property), ("invariant", "Safe"))
        self.assertEqual(status.failure.trace.states[0].variables, {"x": "0"})

    def test_safety_deadlock_and_temporal_outcomes(self):
        for code, exit_code, notice, kind, end in (
            (2110, 12, "Invariant Safe is violated.", "invariant", ()),
            (2114, 11, "Deadlock reached.", "deadlock", ()),
            (2116, 13, "Temporal property Progress was violated.", "liveness",
             (TlcFrame(2218, 4, "2: Stuttering"),)),
        ):
            with self.subTest(code=code):
                failure = classify_tlc((MODE, TlcFrame(code, 1, notice), state(1, 0), *end, FINISH), exit_code).failure
                self.assertEqual(failure.kind, kind)
                self.assertEqual(len(failure.trace.states), 1)

    def test_fail_closed_on_incomplete_or_conflicting_solver_output(self):
        viability_error = TlcFrame(2111, 1, "Could not evaluate invariant")
        violation = TlcFrame(2110, 1, "Invariant Safe is violated.")
        for frames, code in (
            ((MODE, SUCCESS, STATS), 0), ((MODE, SUCCESS, STATS, FINISH), 12),
            ((MODE, viability_error, SUCCESS, STATS, FINISH), 0),
            ((MODE, violation, state(1, 0), FINISH), 0),
            ((MODE, violation, state(1, 0), FINISH), 13),
            ((MODE, violation, viability_error, state(1, 0), FINISH), 12),
            ((MODE, violation, FINISH), 12), ((MODE, SUCCESS, FINISH), 0),
            ((MODE, TlcFrame(2116, 1, "Temporal property P was violated."), state(1, 0), FINISH), 13),
        ):
            with self.subTest(frames=frames, code=code), self.assertRaises(InputError):
                classify_tlc(frames, code)

    def test_compatible_temporal_no_name_fallback_still_requires_valid_trace(self):
        overview = TlcFrame(2116, 1, "Temporal properties were violated.")
        end = TlcFrame(2218, 4, "2: Stuttering")
        self.assertEqual(classify_tlc((MODE, overview, state(1, 0), end, FINISH), 13).failure.property,
                         "temporal properties")
