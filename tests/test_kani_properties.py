import unittest

from refutal.jsonio import InputError
from refutal.kani_output import decode_envelope
from refutal.kani_properties import read_properties

from test_kani_output import sample_export


def property_export(name="check_sample", unwind=8, *, success=1, failures=(), unreachable=(), concrete=False, covers=0):
    raw = sample_export(name, unwind)
    h = raw["harnesses"][0]
    verdict = "FAILURE" if failures else "SUCCESS"
    total = success + len(failures) + len(unreachable)
    h.update(outcome={"kind": "COMPLETED", "verdict": verdict}, n_properties=total + covers, n_failed=len(failures),
             checks={"total": total, "success": success, "failure": [row["id"] for row in failures],
                     "unreachable": list(unreachable), "undetermined": [], "error": [], "unknown": [], "other": []},
             covers={"total": covers}, failed_properties=list(failures), generated_concrete_test=concrete,
             unsupported_constructs=[], warnings_truncated=0, failure_kind="PANICS_ONLY" if failures else "NONE")
    raw["summary"].update(successful=int(not failures), failed=int(bool(failures)), checks_total=total,
                          checks_success=success, covers_total=covers, covers_satisfied=covers)
    return raw


def failed_property(name="check_sample", cls="assertion", desc="sample is below three"):
    return {"id": f"{name}.{cls}.1", "class": cls, "description": desc, "status": "FAILURE",
            "file": "/tmp/private/job/src/lib.rs", "line": "8", "trace_available": True}


class KaniPropertiesTests(unittest.TestCase):
    def test_failing_check_is_distinct_from_unreachable_and_scope_is_portable(self):
        raw = property_export(failures=(failed_property(),), unreachable=("other.assertion.1",), concrete=True)
        properties = read_properties(decode_envelope(raw, "check_sample", 8), "FAILURE")
        self.assertEqual(properties.failures[0].identifier, "check_sample.assertion.1")
        self.assertEqual(properties.failures[0].line, 8)
        self.assertTrue(properties.incomplete)
        self.assertTrue(properties.concrete_generated)

    def test_count_mismatches_and_unsupported_results_fail_closed(self):
        for field, value in (("n_failed", 2), ("n_properties", 99), ("unsupported_constructs", [{}])):
            raw = property_export(failures=(failed_property(),))
            raw["harnesses"][0][field] = value
            with self.subTest(field=field), self.assertRaises(InputError):
                read_properties(decode_envelope(raw, "check_sample", 8), "FAILURE")
        raw = property_export()
        raw["summary"]["successful"] = True
        with self.assertRaises(InputError):
            read_properties(decode_envelope(raw, "check_sample", 8), "SUCCESS")
