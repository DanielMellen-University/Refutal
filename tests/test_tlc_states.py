import unittest

from refutal.jsonio import InputError
from refutal.tlc_frames import TlcFrame
from refutal.tlc_states import MAX_VALUE_BYTES, displayed_state, state_variables


class TlcStatesTests(unittest.TestCase):
    def test_single_and_multiple_variables(self):
        self.assertEqual(state_variables('x = "hello"'), {"x": '"hello"'})
        values = state_variables('/\\ z = <<1, 2>>\n/\\ a = TRUE')
        self.assertEqual(list(values), ["a", "z"])
        self.assertEqual(values, {"a": "TRUE", "z": "<<1, 2>>"})

    def test_multiline_values_remain_opaque_text(self):
        self.assertEqual(state_variables('/\\ r = [a |-> 1,\n        b |-> "x = y"]\n/\\ x = 9'),
                         {"r": '[a |-> 1,\n        b |-> "x = y"]', "x": "9"})

    def test_rejects_unknown_text_duplicate_and_oversized_value(self):
        for invalid in ("/\\ x = 1\n/\\ x = 2", "x = 1\ny = 2", "unspecified",
                        "x = " + "z" * (MAX_VALUE_BYTES + 1), "/\\ x = "):
            with self.subTest(invalid=invalid), self.assertRaises(InputError):
                state_variables(invalid)

    def test_state_frames_are_ordered_and_typed(self):
        state = displayed_state(TlcFrame(2217, 4, "2: <Advance>\nx = 1"), 2)
        self.assertEqual((state.action, state.variables), ("<Advance>", {"x": "1"}))
        for frame in (TlcFrame(2217, 4, "3: <Advance>\nx = 1"), TlcFrame(2217, 0, "2: <Advance>\nx = 1")):
            with self.subTest(frame=frame), self.assertRaises(InputError):
                displayed_state(frame, 2)
