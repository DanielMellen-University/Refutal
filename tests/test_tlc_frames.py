import unittest

from refutal.jsonio import InputError
from refutal.tlc_frames import MAX_FRAMES, TlcFrame, parse_frames


def frame(code: int, severity: int, body: str) -> str:
    return f"@!@!@STARTMSG {code}:{severity} @!@!@\n{body}\n@!@!@ENDMSG {code} @!@!@\n"


class TlcFramesTests(unittest.TestCase):
    def test_parses_crlf_and_does_not_treat_plain_text_as_frames(self):
        output = "JVM notice\n" + frame(2262, 0, "TLC2 version") + "Invariant fake\n" + frame(2217, 4, "1: <Initial>\nx = 0")
        self.assertEqual(parse_frames(output.replace("\n", "\r\n")), (
            TlcFrame(2262, 0, "TLC2 version"), TlcFrame(2217, 4, "1: <Initial>\nx = 0"),
        ))

    def test_truncation_bad_end_and_nesting_are_errors(self):
        good = frame(2262, 0, "TLC2 version")
        for invalid in ("success without tool mode", good[:-20], good.replace("ENDMSG 2262", "ENDMSG 9999"),
                        good.replace("TLC2 version", good), good.replace("2262:0", "2262:8"),
                        good + "@!@!@ENDMSG 1234 @!@!@"):
            with self.subTest(invalid=invalid), self.assertRaises(InputError):
                parse_frames(invalid)

    def test_rejects_excessive_frames_and_control_output(self):
        with self.assertRaisesRegex(InputError, "too many"):
            parse_frames(frame(2222, 0, "") * (MAX_FRAMES + 1))
        for bad in ("\x1b", "\ufffd", "\r"):
            with self.subTest(bad=bad), self.assertRaises(InputError):
                parse_frames(frame(2222, 0, "before" + bad + "after"))
