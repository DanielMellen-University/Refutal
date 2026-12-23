import unittest

from refutal.jsonio import InputError
from refutal.kani_discovery import discover_harnesses


class KaniDiscoveryTests(unittest.TestCase):
    def test_selects_top_level_harnesses_once_in_source_order(self):
        source = """
        #[cfg(kani)]
        #[kani::proof] pub fn first() { assert!(true); }
        const NOTE: &str = "#[kani::proof] fn ignored() {}";
        fn ordinary() {}
        #[kani::proof] fn second() {}
        """
        self.assertEqual(discover_harnesses(source), ("first", "second"))

    def test_does_not_silently_omit_unsupported_proofs(self):
        for source in (
            "fn ordinary() {}",
            "mod inner { #[kani::proof] fn nested() {} }",
            "#[kani::proof] fn generic<T>() {}",
            "#[kani::proof] fn witharg(x: u8) {}",
            "#[kani::proof] fn first() {",
            "#[kani::proof] fn same() {} #[kani::proof] fn same() {}",
        ):
            with self.subTest(source=source), self.assertRaises(InputError):
                discover_harnesses(source)

    def test_caps_harness_count_before_any_process_runs(self):
        source = "\n".join(f"#[kani::proof] fn test_{i}() {{}}" for i in range(9))
        with self.assertRaisesRegex(InputError, "at most 8"):
            discover_harnesses(source)
