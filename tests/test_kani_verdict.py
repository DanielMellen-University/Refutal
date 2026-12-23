import unittest

from refutal.jsonio import InputError
from refutal.kani_output import decode_envelope
from refutal.kani_verdict import classify_kani

from test_kani_properties import failed_property, property_export

SUCCESS = "Check 1: check_sample.assertion.1\n         - Status: SUCCESS\n  - Description: sample is safe\n"


def classify(raw, exit_code=0, stdout=SUCCESS):
    return classify_kani(decode_envelope(raw, "check_sample", 8), exit_code, stdout, 8)


class KaniVerdictTests(unittest.TestCase):
    def test_success_requires_structured_result_and_reachable_substantive_check(self):
        self.assertEqual(classify(property_export()).status, "pass")
        self.assertEqual(classify(property_export(), stdout=SUCCESS.replace(".assertion.", ".unwind.")).status, "skip")
        self.assertEqual(classify(property_export(unreachable=("check_sample.assertion.2",))).status, "skip")
        self.assertEqual(classify(property_export(), stdout="VERIFICATION SUCCESSFUL").status, "skip")
        self.assertEqual(classify(property_export(), stdout=SUCCESS + SUCCESS).status, "skip")
        self.assertEqual(classify(property_export(success=2), stdout=SUCCESS).status, "skip")
        with self.assertRaisesRegex(InputError, "contradicts"):
            classify(property_export(), exit_code=1)

    def test_ordinary_failure_survives_unrelated_unwind_but_unwind_only_is_incomplete(self):
        unwind = failed_property(cls="unwind")
        raw = property_export(failures=(unwind, failed_property()), concrete=True)
        result = classify(raw, exit_code=1)
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.failure.kind, "assertion")
        self.assertIn("verification is incomplete", result.reason)
        self.assertTrue(result.playback_available)
        self.assertEqual(classify(property_export(failures=(unwind,)), exit_code=1).status, "skip")

    def test_partial_harness_outcomes_never_claim_proof(self):
        raw = property_export()
        raw["harnesses"][0]["outcome"] = {"kind": "TIMEOUT"}
        self.assertEqual(classify(raw, exit_code=1).status, "skip")
        raw["harnesses"][0]["outcome"] = {"kind": "OUT_OF_MEMORY"}
        with self.assertRaisesRegex(InputError, "did not complete"):
            classify(raw, exit_code=1)

    def test_coverage_cannot_supply_failed_check_replay_or_proof(self):
        raw = property_export(failures=(failed_property(),), concrete=True, covers=1)
        result = classify(raw, exit_code=1)
        self.assertEqual(result.status, "fail")
        self.assertFalse(result.playback_available)
        self.assertEqual(classify(property_export(covers=1)).status, "skip")

    def test_failure_with_no_trace_remains_a_counterexample_without_concrete_replay(self):
        model_check = {**failed_property(), "trace_available": False}
        result = classify(property_export(failures=(model_check,), concrete=True), exit_code=1)
        self.assertEqual(result.status, "fail")
        self.assertFalse(result.playback_available)
