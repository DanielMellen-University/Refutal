import unittest

from refutal.cbmc_options import CbmcOptions
from refutal.jsonio import InputError


class CbmcOptionTests(unittest.TestCase):
    def test_default_enables_selected_check_classes_and_unwind_proof(self):
        args = CbmcOptions().argv()
        self.assertEqual(args[-1], "model.c")
        for flag in (
            "--json-ui", "--trace", "--all-properties", "--no-standard-checks",
            "--unwinding-assertions", "--bounds-check", "--pointer-check",
            "--signed-overflow-check", "--unsigned-overflow-check",
        ):
            self.assertIn(flag, args)
        self.assertNotIn("--no-assertions", args)

    def test_selected_flags_cannot_be_injected_or_duplicated(self):
        args = CbmcOptions(3, ("pointer",)).argv()
        self.assertEqual(args[args.index("--unwind") + 1], "3")
        self.assertIn("--no-assertions", args)
        self.assertNotIn("--bounds-check", args)
        for value in ((), ("--function",), ("pointer", "pointer"), ([],)):
            with self.subTest(value=value), self.assertRaises(InputError):
                CbmcOptions(checks=value)

    def test_numeric_limits_reject_non_integer_and_bool(self):
        for key, values in (("unwind", (-1, 0, 129, True, "3")), ("timeout", (0, 121, True, 1.0))):
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(InputError):
                    CbmcOptions(**{key: value})
