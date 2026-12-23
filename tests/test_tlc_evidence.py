from pathlib import Path
import unittest
from unittest.mock import patch

from refutal.config import parse_config
from refutal.evidence import run_config
from refutal.jsonio import InputError
from refutal.runner import Result, Violation
from refutal.tlc_run import TlcRecord
from refutal.tlc_trace import decode_trace
from refutal.tlc_verdict import TlcFailure

from test_tlc_config import CONFIG, MODEL
from test_tlc_trace import state


def check(name, skip=None):
    fields = {"name": name, "target": "toy", "adapter": "tla", "tla": MODEL}
    if skip is not None:
        fields["skip"] = skip
    return fields


class TlcEvidenceTests(unittest.TestCase):
    def test_default_and_explicit_skip_never_launch_tlc(self):
        cases = parse_config({**CONFIG, "checks": [check("a"), check("b", "explicitly skipped")]})
        with patch("refutal.evidence.run_tlc") as launch:
            results, witness = run_config(Path("refutal.toml"), cases, collect_witness=True)
        launch.assert_not_called()
        self.assertIsNone(witness)
        self.assertEqual([r.outcome for r in results], ["skipped", "skipped"])
        self.assertIn("--allow-tlc", results[0].reason)
        self.assertEqual(results[1].reason, "explicitly skipped")

    def test_enforces_opted_in_case_cap_before_launch(self):
        cases = parse_config({**CONFIG, "checks": [check("a"), check("b"), check("c")]})
        with patch("refutal.evidence.run_tlc") as launch, self.assertRaisesRegex(InputError, "two TLC"):
            run_config(Path("refutal.toml"), cases, allow_tlc=True)
        launch.assert_not_called()

    def test_result_and_witness_retain_only_normalized_evidence(self):
        cases = parse_config({**CONFIG, "checks": [check("a")]})
        fail = TlcFailure("invariant", "Safe", decode_trace((state(1, 0),)))
        record = TlcRecord(Result("a", "fail", 1, Violation(0, "Safe",
                           "TLC reported: invariant counterexample in the configured model")),
                           fail, "a" * 64, "TLC2 fixture")
        with patch("refutal.evidence.run_tlc", return_value=record):
            results, witness = run_config(Path("refutal.toml"), cases, allow_tlc=True, collect_witness=True)
        self.assertEqual((results[0].outcome, results[0].scope), ("counterexample", "bounded_tlc_model"))
        self.assertEqual(results[0].tool_versions["tlc"], "TLC2 fixture")
        self.assertNotIn("None", results[0].reason)
        self.assertIn(MODEL["spec_sha256"], results[0].reason)
        self.assertEqual(witness["kind"], "tlc")
        self.assertNotIn("command", witness)
