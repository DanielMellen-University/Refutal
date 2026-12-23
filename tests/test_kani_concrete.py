import unittest

from refutal.jsonio import InputError
from refutal.kani_concrete import concrete_values, extract_concrete


def printed(name="check_sample", vectors="        vec![3, 0],"):
    return f"""Progress
Concrete playback unit test for `{name}`:
```
/// comment, not trusted Rust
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
        self.assertEqual(extract_concrete(printed(), "check_sample"), ((3, 0),))
        self.assertEqual(extract_concrete(printed(vectors=""), "check_sample"), ())
        self.assertIsNone(extract_concrete(printed(), "other"))
        self.assertIsNone(extract_concrete(printed() + printed(), "check_sample"))

    def test_never_passes_compiler_output_code_through(self):
        for change in ("vec![256],", "vec![3]; panic!(),", "vec![u8::MAX],", "std::fs::read(\"secret\");"):
            with self.subTest(change=change):
                self.assertIsNone(extract_concrete(printed(vectors=change), "check_sample"))
        modified = printed().replace("concrete_playback_run(concrete_vals, check_sample)",
                                     "concrete_playback_run(concrete_vals, different)")
        self.assertIsNone(extract_concrete(modified, "check_sample"))
        for groups in ([[True]], [[-1]], [[256]], [[0] * 2049], [[]] * 65):
            with self.subTest(length=len(groups)), self.assertRaises(InputError):
                concrete_values(groups)
