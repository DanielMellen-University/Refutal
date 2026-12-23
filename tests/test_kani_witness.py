from copy import deepcopy
import unittest

from refutal.jsonio import InputError
from refutal.kani_model import parse_kani_model
from refutal.kani_properties import KaniProperty
from refutal.kani_witness import build_kani_witness, replay_kani


def sample_witness(groups=((3,),)):
    model = parse_kani_model({"source": "fixture.rs", "sha256": "a" * 64})
    return build_kani_witness(
        "fixture::check_sample", "check_sample", model, "x86_64-unknown-linux-gnu",
        KaniProperty("check_sample.assertion.1", "assertion", "sample below three", 8, True), groups,
    )


class KaniWitnessTests(unittest.TestCase):
    def test_source_free_replay_reproduces_check_and_optional_unit_test(self):
        result, test = replay_kani(sample_witness())
        self.assertEqual(result.violation.detail, "fixture.rs:8: sample below three")
        self.assertIn("vec![3],", test)
        evidence, no_test = replay_kani(sample_witness(None))
        self.assertEqual(evidence, result)
        self.assertIsNone(no_test)

    def test_forged_check_and_out_of_range_values_are_not_replayed(self):
        witness = sample_witness()
        for key, value in (("case", "fixture::different"), ("bytes", [[-1]]), ("version", True),
                           ("target", "/path/not/target"), ("violation", {"step": 0})):
            with self.subTest(key=key), self.assertRaises(InputError):
                replay_kani({**witness, key: value})
        altered = deepcopy(witness)
        altered["failure"]["line"] = 9
        with self.assertRaisesRegex(InputError, "does not reproduce"):
            replay_kani(altered)

    def test_saved_concrete_bytes_require_the_recorded_failed_trace(self):
        witness = sample_witness()
        witness["failure"]["trace_available"] = False
        with self.assertRaisesRegex(InputError, "recorded failed-property trace"):
            replay_kani(witness)
