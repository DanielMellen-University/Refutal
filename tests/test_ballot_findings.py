"""Offline checks for the Ballot findings lane (RF-014)."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC_DIR = ROOT / "findings" / "specs" / "ballot"
REPORT = ROOT / "findings" / "ballot.md"
PIN = "a38b43119fd2a3dd5c066066296dba7a1b5174af"


class BallotModelTests(unittest.TestCase):
    def test_adapter_accepts_the_pinned_standalone_inputs(self):
        from refutal.config import read_config
        from refutal.tlc_lex import check_standalone
        from refutal.tlc_source import read_tlc_source

        config = SPEC_DIR / "refutal.toml"
        checks = read_config(config)
        self.assertEqual(
            [check.case.name for check in checks],
            ["ballot-election-three", "ballot-election-five", "ballot-election-one"],
        )
        for check in checks:
            with self.subTest(check=check.case.name):
                self.assertEqual(check.target, "DanielMellen-University/Ballot")
                self.assertIsNotNone(check.tla)
                source = read_tlc_source(config.parent, check.tla)
                check_standalone(check.tla, source)

    def test_model_states_the_safety_invariants(self):
        text = (SPEC_DIR / "BallotElection.tla").read_text(encoding="utf-8")
        for name in ("OneLeaderPerTerm", "OneVotePerTerm", "LeaderHasMajority",
                     "TermsNeverGoBackwards", "Grant", "BecomeLeader"):
            self.assertIn(name, text)
        for cfg in ("Three.cfg", "Five.cfg", "One.cfg"):
            config = (SPEC_DIR / cfg).read_text(encoding="utf-8")
            self.assertIn("INVARIANT OneLeaderPerTerm", config)
