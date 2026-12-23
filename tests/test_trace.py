import unittest

from refutal.jsonio import InputError
from refutal.trace import parse_states


class TraceTests(unittest.TestCase):
    def test_array_of_objects_preserves_order(self):
        self.assertEqual(parse_states([{}, {"next": 1}]), [{}, {"next": 1}])

    def test_rejects_empty_or_wrong_shape(self):
        for invalid in ([], {}, None, [[1]], [1]):
            with self.subTest(invalid=invalid):
                with self.assertRaises(InputError):
                    parse_states(invalid)
        with self.assertRaisesRegex(InputError, "step 1"):
            parse_states([{}, None])
