from pathlib import Path
import unittest

from refutal.cbmc_source import read_pinned_source
from refutal.config import read_config

FIXTURES = Path(__file__).resolve().parents[1] / "examples" / "cbmc"
CONFIG = FIXTURES / "refutal.toml"


class CbmcFixtureTests(unittest.TestCase):
    def test_example_config_pins_two_standalone_model_sources(self):
        checks = read_config(CONFIG)
        self.assertEqual([check.case.name for check in checks], ["sample-pass", "sample-fail"])
        sources = [read_pinned_source(CONFIG, check.cbmc) for check in checks]
        self.assertIn(b"sample <= 3u", sources[0])
        self.assertIn(b"sample < 3u", sources[1])
        self.assertTrue(all(b'__CPROVER_input("sample", sample)' in source for source in sources))
