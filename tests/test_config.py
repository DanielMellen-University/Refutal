from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.config import read_config
from refutal.jsonio import InputError

CONFIG = """version = 1
[[targets]]
name = "demo"
repo = "example/demo"

[[checks]]
name = "bounded"
target = "demo"
adapter = "trace"
trace = "trace.json"

[[checks.rules]]
name = "limit"
field = "size"
rule = "integer_range"
minimum = 0
maximum = 3
"""


class ConfigTests(unittest.TestCase):
    def read(self, config=CONFIG):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "refutal.toml"
            path.write_text(config, encoding="utf-8")
            return read_config(path)

    def test_target_repositories_are_opaque_metadata(self):
        checks = self.read()
        self.assertEqual(checks[0].target, "example/demo")
        self.assertEqual(checks[0].case.name, "bounded")
        self.assertEqual(checks[0].case.checks[0].rule, "integer_range")

    def test_rejects_invalid_target_or_executable_config(self):
        for bad in (
            CONFIG.replace('"example/demo"', '"https://example.org/demo"'),
            CONFIG.replace('target = "demo"', 'target = "missing"'),
            CONFIG.replace('adapter = "trace"', 'command = "python custom.py"\nadapter = "trace"'),
            CONFIG.replace("maximum = 3", "maximum = inf"),
            CONFIG.replace("maximum = 3", "maximum = 2001-01-01"),
            CONFIG.replace("version = 1", "version = true"),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(InputError):
                    self.read(bad)

    def test_config_path_cannot_escape_manifest_root(self):
        with self.assertRaisesRegex(InputError, "relative path"):
            self.read(CONFIG.replace('"trace.json"', '"../trace.json"'))
