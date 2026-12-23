from copy import deepcopy
import unittest

from refutal.jsonio import InputError
from refutal.kani_options import CRATE_NAME, KANI_VERSION
from refutal.kani_output import decode_envelope


def sample_export(name="check_sample", unwind=8):
    return {
        "schema_version": "0.1.0",
        "tools": {"kani": KANI_VERSION},
        "target": "x86_64-unknown-linux-gnu",
        "outcome": {"kind": "COMPLETED"},
        "run_state": "COMPLETE",
        "harness_selection": {"requested_filters": [name], "exact": True, "unmatched_filters": [], "matched_count": 1},
        "configuration": {"cbmc_args": [], "coverage_enabled": False, "checks": {
            "memory_safety": True, "overflow": True, "unwinding": True, "undefined_function": True,
            "assertion_reach_checks": True, "assert_contracts": True,
            "ignore_global_asm": False, "extra_pointer_checks": False, "prove_safety_only": False,
        }},
        "harnesses": [{"name": name, "crate_name": CRATE_NAME, "resolved_unwind": unwind,
                       "has_loop_contracts": False, "has_refcount_caveat": False, "contract": None,
                       "is_automatically_generated": False,
                       "attributes": {"kind": "Proof", "should_panic": False, "solver": None, "unwind_value": None,
                                      "stubs": [], "verified_stubs": []}}],
        "summary": {"total": 1},
    }


class KaniEnvelopeTests(unittest.TestCase):
    def test_matches_exact_harness_bound_and_tool_version(self):
        decoded = decode_envelope(sample_export(unwind=3), "check_sample", 3)
        self.assertEqual(decoded.target, "x86_64-unknown-linux-gnu")
        self.assertEqual(decoded.harness["name"], "check_sample")

    def test_rejects_incomplete_or_wrong_run_identity_before_interpreting_a_result(self):
        raw = sample_export()
        for key, value in (("run_state", "INCOMPLETE"), ("run_state", "PARTIAL"), ("schema_version", "2"),
                           ("tools", {"kani": "0.1.0"}), ("harnesses", [])):
            with self.subTest(key=key, value=value), self.assertRaises(InputError):
                decode_envelope({**raw, key: value}, "check_sample", 8)
        with self.assertRaisesRegex(InputError, "requested harness"):
            decode_envelope(raw, "other", 8)
        with self.assertRaisesRegex(InputError, "bound"):
            decode_envelope(raw, "check_sample", 9)

    def test_rejects_disabled_safety_checks_stubbed_or_reinterpreted_proof(self):
        raw = sample_export()
        for field, value in (("unwinding", False), ("assertion_reach_checks", 1), ("prove_safety_only", True)):
            current = deepcopy(raw)
            current["configuration"]["checks"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(InputError, "changed verification settings"):
                decode_envelope(current, "check_sample", 8)
        raw["harnesses"][0]["attributes"]["should_panic"] = True
        with self.assertRaisesRegex(InputError, "out-of-scope"):
            decode_envelope(raw, "check_sample", 8)
