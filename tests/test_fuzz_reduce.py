from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_build import BuiltHarness
from refutal.fuzz_reduce import minimize_crash
from refutal.fuzz_tools import FuzzTools


class FuzzReduceTests(unittest.TestCase):
    def test_builtin_engine_uses_delta_minimization(self):
        built = BuiltHarness("builtin", ("/bin/true",), None, None)
        with TemporaryDirectory() as tmp:
            result = minimize_crash(Path(tmp), built, FuzzTools("builtin"), {}, b"zzBUG!zz", lambda d: b"BUG!" in d, 5)
        self.assertEqual(result.data, b"BUG!")
        self.assertEqual(result.method, "delta")
        self.assertIsNone(result.command)

    def test_missing_engine_minimizer_falls_back_to_delta(self):
        built = BuiltHarness("afl", ("/bin/true",), Path("/bin/true"), None)
        with TemporaryDirectory() as tmp:
            result = minimize_crash(Path(tmp), built, FuzzTools("afl"), {}, b"aBUGb", lambda d: b"BUG" in d, 5)
        self.assertEqual(result.data, b"BUG")
        self.assertEqual(result.method, "delta")

    def test_non_failing_candidate_is_not_accepted(self):
        built = BuiltHarness("builtin", ("/bin/true",), None, None)
        with TemporaryDirectory() as tmp:
            result = minimize_crash(Path(tmp), built, FuzzTools("builtin"), {}, b"abc", lambda d: False, 5)
        self.assertEqual(result.data, b"abc")
