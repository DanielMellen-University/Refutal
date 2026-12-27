from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.config import read_config
from refutal.jsonio import InputError

HEAD = 'version = 1\n[[targets]]\nname = "demo"\nrepo = "DanielMellen-University/Refutal"\n'


def write_config(root, body):
    path = Path(root) / "refutal.toml"
    path.write_text(HEAD + body, encoding="utf-8")
    return path


class FuzzConfigTests(unittest.TestCase):
    def test_fuzz_table_is_parsed_with_seed_and_budget(self):
        with TemporaryDirectory() as tmp:
            path = write_config(tmp, (
                '[[checks]]\nname = "crash"\ntarget = "demo"\nadapter = "fuzz"\n'
                '[checks.fuzz]\nsource = "h.c"\nsha256 = "' + "b" * 64 + '"\nlanguage = "c"\n'
                'engine = "builtin"\nseed = 7\ntime_budget = 3\n'
            ))
            check, = read_config(path)
        self.assertEqual(check.case.adapter, "fuzz")
        self.assertEqual((check.fuzz.source, check.fuzz.engine, check.fuzz.seed, check.fuzz.time_budget), ("h.c", "builtin", 7, 3))

    def test_fuzz_adapter_without_table_stays_planned(self):
        with TemporaryDirectory() as tmp:
            check, = read_config(write_config(tmp, '[[checks]]\nname = "later"\ntarget = "demo"\nadapter = "fuzz"\n'))
        self.assertIsNone(check.fuzz)

    def test_fuzz_table_requires_fuzz_adapter(self):
        with TemporaryDirectory() as tmp:
            path = write_config(tmp, (
                '[[checks]]\nname = "bad"\ntarget = "demo"\nadapter = "trace"\ntrace = "t.json"\n'
                'rules = [{name = "p", rule = "present", field = "x"}]\n'
                '[checks.fuzz]\nsource = "h.c"\nsha256 = "' + "b" * 64 + '"\nlanguage = "c"\n'
            ))
            with self.assertRaises(InputError):
                read_config(path)

    def test_invalid_fuzz_table_is_rejected(self):
        with TemporaryDirectory() as tmp:
            path = write_config(tmp, (
                '[[checks]]\nname = "bad"\ntarget = "demo"\nadapter = "fuzz"\n'
                '[checks.fuzz]\nsource = "h.c"\nsha256 = "' + "b" * 64 + '"\nlanguage = "c"\ntime_budget = 0\n'
            ))
            with self.assertRaises(InputError):
                read_config(path)
