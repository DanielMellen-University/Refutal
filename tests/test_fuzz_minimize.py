import unittest

from refutal.fuzz_minimize import delta_minimize


class FuzzMinimizeTests(unittest.TestCase):
    def test_reduces_to_the_required_marker(self):
        calls = []

        def fails(data):
            calls.append(data)
            return b"BUG!" in data

        result, attempts = delta_minimize(b"xxxxBUG!yyyyyyyy", fails)
        self.assertEqual(result, b"BUG!")
        self.assertEqual(attempts, len(calls) - 1)

    def test_keeps_input_that_does_not_fail(self):
        self.assertEqual(delta_minimize(b"abc", lambda data: False), (b"abc", 0))

    def test_empty_input_is_unchanged(self):
        self.assertEqual(delta_minimize(b"", lambda data: True), (b"", 0))

    def test_attempt_limit_stops_minimization(self):
        result, attempts = delta_minimize(bytes(range(64)), lambda data: True, max_attempts=3)
        self.assertLessEqual(attempts, 3)
        self.assertGreater(attempts, 0)
        self.assertLess(len(result), 64)

    def test_result_is_deterministic(self):
        def check(data):
            return data.count(b"a") >= 2
        self.assertEqual(delta_minimize(b"xaxbxax", check), delta_minimize(b"xaxbxax", check))
        self.assertEqual(delta_minimize(b"xaxbxax", check)[0], b"aa")
