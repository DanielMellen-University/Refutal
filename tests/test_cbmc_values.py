import unittest

from refutal.cbmc_values import evidence_value
from refutal.jsonio import InputError


class CbmcValueTests(unittest.TestCase):
    def test_preserves_typed_values_without_reinterpreting(self):
        value = {"name": "integer", "data": "3", "binary": "0011", "more": [True, None, -9]}
        self.assertEqual(evidence_value(value), value)

    def test_rejects_nonportable_values(self):
        for value in (float("inf"), float("nan"), {"large": "x" * 1025}, [0] * 65, 10**100):
            with self.subTest(value=str(value)[:30]), self.assertRaises(InputError):
                evidence_value(value)

    def test_nested_objects_have_a_limit(self):
        value = 1
        for _ in range(10):
            value = {"nested": value}
        with self.assertRaisesRegex(InputError, "nesting"):
            evidence_value(value)
