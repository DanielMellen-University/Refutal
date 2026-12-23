import unittest

from refutal.jsonio import InputError
from refutal.tlc_options import TlcOptions


class TlcOptionsTests(unittest.TestCase):
    def test_default_and_endpoint_timeouts(self):
        self.assertEqual(TlcOptions().timeout, 30)
        for value in (1, 60):
            self.assertEqual(TlcOptions(value).timeout, value)

    def test_rejects_unbounded_or_coerced_timeouts(self):
        for value in (0, -1, 61, 1.0, True, "2", None):
            with self.subTest(value=value), self.assertRaises(InputError):
                TlcOptions(value)
