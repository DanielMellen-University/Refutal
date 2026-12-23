import unittest

from refutal.cbmc_output import CbmcOutput, CbmcProperty
from refutal.cbmc_verdict import classify_cbmc
from refutal.jsonio import InputError


def prop(status, identifier="main.assertion.1"):
    return CbmcProperty(identifier, "bounded sample", status, None, None)


class CbmcVerdictTests(unittest.TestCase):
    def test_success_failure_and_unreachability_are_distinct(self):
        passed = classify_cbmc(CbmcOutput("CBMC 6", "success", (prop("SUCCESS"),)), 0, 3)
        self.assertEqual(passed.status, "pass")
        self.assertIn("unwind 3", passed.reason)
        failure = prop("FAILURE")
        failed = classify_cbmc(CbmcOutput("CBMC 6", "failure", (failure,)), 10, 3)
        self.assertEqual(failed.status, "fail")
        self.assertIs(failed.failed, failure)
        self.assertEqual(classify_cbmc(CbmcOutput("CBMC 6", "success", (prop("UNREACHABLE"),)), 0, 3).status, "skip")

    def test_unwind_limit_unknown_and_tool_disagreement_fail_closed(self):
        failure = prop("FAILURE", "main.unwind.0")
        self.assertIn("unwind limit", classify_cbmc(CbmcOutput("CBMC 6", "failure", (failure,)), 10, 4).reason)
        unknown = (prop("UNKNOWN"),)
        self.assertEqual(classify_cbmc(CbmcOutput("CBMC 6", "inconclusive", unknown), 5, 4).status, "skip")
        with self.assertRaisesRegex(InputError, "disagree"):
            classify_cbmc(CbmcOutput("CBMC 6", "success", (prop("SUCCESS"),)), 10, 4)
        with self.assertRaisesRegex(InputError, "disagree"):
            classify_cbmc(CbmcOutput("CBMC 6", "failure", ()), 10, 4)

    def test_real_assertion_is_not_hidden_by_an_unrelated_unwind_failure(self):
        cutoff, real = prop("FAILURE", "other.unwind.0"), prop("FAILURE", "main.assertion.3")
        for failures in ((cutoff, real), (real, cutoff)):
            result = classify_cbmc(CbmcOutput("CBMC 6", "failure", failures), 10, 4)
            self.assertEqual(result.status, "fail")
            self.assertIs(result.failed, real)
            self.assertIn("verification is incomplete", result.scope_note)
        only_unwind = classify_cbmc(CbmcOutput("CBMC 6", "failure", (cutoff,)), 10, 4)
        self.assertEqual(only_unwind.status, "skip")
        self.assertIsNone(only_unwind.failed)

    def test_a_successful_unwind_check_alone_is_not_a_model_proof(self):
        unwind = prop("SUCCESS", "main.unwind.0")
        no_properties = classify_cbmc(CbmcOutput("CBMC 6", "success", (unwind,)), 0, 4)
        self.assertEqual(no_properties.status, "skip")
        self.assertIn("beyond unwind checks", no_properties.reason)
        proved = classify_cbmc(CbmcOutput("CBMC 6", "success", (unwind, prop("SUCCESS"))), 0, 4)
        self.assertEqual(proved.status, "pass")
        self.assertIn("verified 1 property", proved.reason)

    def test_generated_unwind_suffix_does_not_match_user_function_or_message(self):
        model = CbmcProperty("unwind.assertion.1", "unwinding assertion is a user label", "FAILURE", None, None)
        result = classify_cbmc(CbmcOutput("CBMC 6", "failure", (model,)), 10, 4)
        self.assertIs(result.failed, model)
        recursion = prop("FAILURE", "helper.recursion")
        result = classify_cbmc(CbmcOutput("CBMC 6", "failure", (recursion,)), 10, 4)
        self.assertEqual(result.status, "skip")

    def test_inconclusive_exit_cannot_hide_a_contradictory_failed_property(self):
        output = CbmcOutput("CBMC 6", "inconclusive", (prop("UNKNOWN", "example.unknown.1"), prop("FAILURE")))
        with self.assertRaisesRegex(InputError, "disagree"):
            classify_cbmc(output, 5, 4)
