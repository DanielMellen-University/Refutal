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


class NativeTlcExampleTests(unittest.TestCase):
    def test_trusted_local_tool_passes_and_fails_the_synthetic_cases(self):
        import os

        from refutal.evidence import run_config
        from refutal.tlc_install import find_tlc
        from refutal.tlc_witness import replay_tlc, restore_states

        if find_tlc(EXAMPLES, os.environ) is None:
            self.skipTest("requires installed Java and an explicitly pinned local TLC jar")
        outcomes, witness = run_config(CONFIG, read_config(CONFIG), allow_tlc=True, collect_witness=True)
        self.assertEqual([case.outcome for case in outcomes], ["proved", "counterexample"],
                         [case.reason for case in outcomes])
        self.assertEqual([case.scope for case in outcomes], ["bounded_tlc_model", "bounded_tlc_model"])
        self.assertEqual(replay_tlc(witness).violation.invariant, "BelowLimit")
        self.assertEqual(restore_states(witness["states"]), [{"count": "0"}, {"count": "1"}, {"count": "2"}])
