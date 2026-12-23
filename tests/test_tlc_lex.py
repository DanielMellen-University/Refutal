import unittest

from refutal.jsonio import InputError
from refutal.tlc_lex import check_standalone, visible_tokens
from refutal.tlc_source import TlcSource

from test_tlc_source import model_for


class StandaloneTests(unittest.TestCase):
    def run_check(self, spec, cfg=b"SPECIFICATION Spec\n"):
        check_standalone(model_for(spec, cfg), TlcSource(spec, cfg))

    def test_bundled_extensions_and_comments(self):
        self.run_check(b'---- MODULE Toy ----\r\nEXTENDS Naturals, (* INSTANCE (* Other *) *)\nSequences\n'
                       b'Label == "EXTENDS IOUtils"\n\\* INSTANCE Outside\n====\n')

    def test_preflight_rejects_additional_or_mismatched_module(self):
        for spec in (b"---- MODULE Different ----\n====",
                     b"---- MODULE Toy ----\n---- MODULE Another ----\n===="):
            with self.subTest(spec=spec), self.assertRaisesRegex(InputError, "one standalone module"):
                self.run_check(spec)

    def test_preflight_rejects_external_modules_and_io_modules(self):
        for clause in (b"EXTENDS Outside", b"EXTENDS IOUtils", b"INSTANCE Naturals"):
            with self.subTest(clause=clause), self.assertRaises(InputError):
                self.run_check(b"---- MODULE Toy ----\n" + clause + b"\n====")

    def test_directives_do_not_alter_trace_shape_or_deadlock(self):
        for cfg in (b"ALIAS Abs", b"VIEW Abs", b"SYMMETRY Perms", b"CHECK_DEADLOCK (* why *) FALSE"):
            with self.subTest(cfg=cfg), self.assertRaises(InputError):
                self.run_check(b"---- MODULE Toy ----\n====", cfg)

    def test_unterminated_comments_and_quotes(self):
        for value in ('(* unclosed', '"line\nnext"', '"escaped\\"'):
            with self.subTest(value=value), self.assertRaises(InputError):
                visible_tokens(value)
