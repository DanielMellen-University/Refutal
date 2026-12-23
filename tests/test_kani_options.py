import unittest

from refutal.jsonio import InputError
from refutal.kani_options import KaniOptions, harness_name


class KaniOptionsTests(unittest.TestCase):
    def test_fixed_argv_selects_exactly_one_harness(self):
        argv = KaniOptions(unwind=5).argv("check_sample")
        self.assertEqual(argv[:7], ("kani", "--harness", "check_sample", "--exact", "--unwind", "5", "-Z"))
        self.assertIn("kani-result.json", argv)
        self.assertIn("--concrete-playback=print", argv)
        self.assertEqual(argv.count("--harness"), 1)
        self.assertIn("--output-format=regular", argv)
        self.assertNotIn("--output-format=old", argv)

    def test_rejects_unsupported_names_and_unbounded_options(self):
        for value in ("--tests", "nested::test", "r#type", "bad test", "fn", "_", "a" * 81, None):
            with self.subTest(value=value), self.assertRaises(InputError):
                harness_name(value)
        for data in ({"timeout": 121}, {"timeout": False}, {"unwind": 0}, {"unwind": 65}, {"unwind": 1.0}):
            with self.subTest(data=data), self.assertRaises(InputError):
                KaniOptions(**data)
