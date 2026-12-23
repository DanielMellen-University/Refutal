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

    def test_rejects_file_macros_external_modules_and_solver_or_flag_attributes(self):
        for extra in (
            'mod external;', 'extern crate external;', '#![feature(rustc_attrs)]',
            'macro_rules! sample { () => { 1 } }',
            '#[path = "outside.rs"] mod outside {}', '#[kani::solver(path = "program")] fn other() {}',
            '#[cfg_attr(kani, kani::solver(path = "program"))] fn other() {}',
            '#[kani::unwind(99)] fn other() {}', '#[should_panic] fn other() {}',
            '#[::kani::solver(path = "program")] fn other() {}',
            'use kani as alias; #[alias::solver(path = "program")] fn other() {}',
            'const SECRET: &str = include_str!("/private/path");',
            'const SECRET: Option<&str> = option_env!("PRIVATE_VALUE");',
        ):
            with self.subTest(extra=extra), self.assertRaises(InputError):
                discover_harnesses(extra + " #[kani::proof] fn check() {}")
