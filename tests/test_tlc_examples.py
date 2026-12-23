from pathlib import Path
import unittest

from refutal.config import read_config
from refutal.tlc_lex import check_standalone
from refutal.tlc_source import read_tlc_source


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "tla"
CONFIG = EXAMPLES / "refutal.toml"


class TlcExampleTests(unittest.TestCase):
    def test_example_model_and_dual_pins_match_on_every_host(self):
        safe, unsafe = read_config(CONFIG)
        self.assertEqual((safe.case.name, unsafe.case.name), ("sample-pass", "sample-fail"))
        snapshots = [read_tlc_source(EXAMPLES, entry.tla) for entry in (safe, unsafe)]
        self.assertEqual(snapshots[0].spec, snapshots[1].spec)
        self.assertNotEqual(snapshots[0].config, snapshots[1].config)
        for entry, snapshot in zip((safe, unsafe), snapshots):
            check_standalone(entry.tla, snapshot)
