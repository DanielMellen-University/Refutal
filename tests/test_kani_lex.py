import unittest
from unittest.mock import patch

from refutal.jsonio import InputError
from refutal.kani_lex import rust_tokens


class KaniLexTests(unittest.TestCase):
    def test_comments_and_literals_cannot_create_attribute_tokens(self):
        code = r'''
        /* #[kani::proof] /* nested */ fn ignored() {} */
        const TEXT: &str = r#"#[kani::proof] " fn ignored() {}"#;
        const RAW: &[u8] = br##"#[kani::proof]"##;
        const CH: char = '[';
        // #[kani::proof]
        #[kani::proof] fn real() {}
        '''
        tokens = rust_tokens(code)
        self.assertEqual(tokens.count("proof"), 1)
        self.assertEqual(tokens.count("<literal>"), 3)
        self.assertIn("real", tokens)
        self.assertNotIn("ignored", tokens)

    def test_lifetimes_and_escaped_quotes_do_not_confuse_the_reader(self):
        tokens = rust_tokens(r'''fn s<'a>(x: &'a str) { let q = "\""; let c = '\''; }''')
        self.assertEqual(tokens.count("'a"), 2)
        self.assertEqual(tokens.count("<literal>"), 2)

    def test_fails_closed_for_unterminated_input_and_bounded_tokens(self):
        for source in ('/* unclosed', 'r#"unclosed', '"unclosed'):
            with self.subTest(source=source), self.assertRaises(InputError):
                rust_tokens(source)
        with patch("refutal.kani_lex.MAX_TOKENS", 3), self.assertRaisesRegex(InputError, "discovery tokens"):
            rust_tokens("fn f() {}")
