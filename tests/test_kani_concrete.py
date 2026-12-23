import unittest

from refutal.jsonio import InputError
from refutal.kani_concrete import concrete_values, extract_concrete
from refutal.kani_properties import KaniProperty


FAILURE = KaniProperty("check_sample.assertion.1", "assertion", "sample is below three", 8, True)


def printed(name="check_sample", vectors="        vec![3, 0],", *, kind=FAILURE.kind, description=FAILURE.description):
    return f"""Progress
Concrete playback unit test for `{name}`:
```
/// comment, not trusted Rust
/// Check for `{kind}`: "{description}"
#[test]
fn kani_concrete_playback_{name}_4092() {{
    let concrete_vals: Vec<Vec<u8>> = vec![
        // 3
{vectors}
    ];
    kani::concrete_playback_run(concrete_vals, {name});
}}
```
"""


class KaniConcreteTests(unittest.TestCase):
    def test_recovers_numbers_only_from_one_exact_harness_test(self):
        self.assertEqual(extract_concrete(printed(), "check_sample", FAILURE), ((3, 0),))
        self.assertEqual(extract_concrete(printed(vectors=""), "check_sample", FAILURE), ())
        self.assertIsNone(extract_concrete(printed(), "other", FAILURE))
        self.assertIsNone(extract_concrete(printed() + printed(), "check_sample", FAILURE))

    def test_never_passes_compiler_output_code_through(self):
        for change in ("vec![256],", "vec![3]; panic!(),", "vec![u8::MAX],", "std::fs::read(\"secret\");"):
            with self.subTest(change=change):
                self.assertIsNone(extract_concrete(printed(vectors=change), "check_sample", FAILURE))
        modified = printed().replace("concrete_playback_run(concrete_vals, check_sample)",
                                     "concrete_playback_run(concrete_vals, different)")
        self.assertIsNone(extract_concrete(modified, "check_sample", FAILURE))
        for groups in ([[True]], [[-1]], [[256]], [[0] * 2049], [[]] * 65):
            with self.subTest(length=len(groups)), self.assertRaises(InputError):
                concrete_values(groups)

    def test_rejects_validly_formatted_bytes_for_a_different_failed_check(self):
        for output in (printed(kind="cover"), printed(description="a different assertion"),
                       printed().replace("/// Check for", "// not a verified check for")):
            with self.subTest(output=output):
                self.assertIsNone(extract_concrete(output, "check_sample", FAILURE))
