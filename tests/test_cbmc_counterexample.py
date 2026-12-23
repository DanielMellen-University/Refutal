import unittest

from refutal.cbmc_counterexample import cbmc_counterexample
from refutal.cbmc_location import ModelLocation
from refutal.cbmc_output import CbmcProperty
from refutal.jsonio import InputError

from test_cbmc_trace import PROPERTY, TRACE


class CbmcCounterexampleTests(unittest.TestCase):
    def test_refutal_result_matches_the_counterexample_prefix(self):
        found = cbmc_counterexample("bounded", "harness.c", CbmcProperty(
            PROPERTY, "failing assertion", "FAILURE", None, TRACE,
        ), "unwind 4")
        self.assertEqual(found.result.status, "fail")
        self.assertEqual(found.result.inspected_steps, 3)
        self.assertEqual(found.result.violation.step, 2)
        self.assertEqual(found.result.violation.invariant, PROPERTY)
        self.assertIn("harness.c:7", found.result.violation.detail)

    def test_location_falls_back_to_the_property_but_never_a_host_file(self):
        trace = [dict(TRACE[2], sourceLocation={"file": "/usr/include/assert.h", "line": 4})]
        location = ModelLocation("harness.c", 17, "main")
        found = cbmc_counterexample("bounded", "harness.c", CbmcProperty(
            PROPERTY, "failure", "FAILURE", location, trace,
        ), "unwind 4")
        self.assertEqual(found.steps[-1]["sourceLocation"]["line"], 17)
        with self.assertRaisesRegex(InputError, "failing line"):
            cbmc_counterexample("bounded", "harness.c", CbmcProperty(
                PROPERTY, "failure", "FAILURE", None, trace,
            ), "unwind 4")

    def test_trace_crossing_a_failed_unwind_check_is_not_a_model_witness(self):
        crossed = [TRACE[0], {"stepType": "failure", "property": "main.unwind.0", "reason": "limit"}, TRACE[2]]
        with self.assertRaisesRegex(InputError, "crosses a failed unwind"):
            cbmc_counterexample("bounded", "harness.c", CbmcProperty(
                PROPERTY, "failure", "FAILURE", None, crossed,
            ), "unwind 4")
