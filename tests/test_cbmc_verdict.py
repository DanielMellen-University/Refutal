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
