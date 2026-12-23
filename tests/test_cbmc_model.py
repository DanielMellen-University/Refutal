import unittest

from refutal.cbmc_model import parse_cbmc_model
from refutal.jsonio import InputError


class CbmcModelTests(unittest.TestCase):
    def test_accepts_only_declarative_input(self):
        model = parse_cbmc_model({
            "source": "examples/cases/queue-test.c", "sha256": "a" * 64,
            "unwind": 4, "checks": ["pointer", "assertions"], "timeout": 9,
        })
        self.assertEqual(model.source, "examples/cases/queue-test.c")
        self.assertEqual(model.options.checks, ("pointer", "assertions"))
        self.assertEqual(model.options.timeout, 9)

    def test_unknown_options_and_non_portable_c_paths_rejected(self):
        good = {"source": "safe.c", "sha256": "0" * 64}
        for alteration in (
            {"command": ["cbmc"]}, {"flags": ["--function"]}, {"source": "../unsafe.c"},
            {"source": "/absolute.c"}, {"source": "drive:c.c"}, {"source": "p\\main.c"},
            {"source": "p//main.c"}, {"source": "--flag.c"}, {"source": "main.cpp"}, {"source": "NUL.c"}, {"source": "com1/harness.c"},
            {"source": "part./main.c"},
            {"sha256": "A" * 64}, {"checks": "pointer"}, {"unwind": 0},
        ):
            with self.subTest(alteration=alteration), self.assertRaises(InputError):
                parse_cbmc_model({**good, **alteration})
