"""The summary sink is opt-in, append-only and bounded."""

from pathlib import Path
import tempfile
import unittest

from refutal.jsonio import InputError
from refutal.summary_file import open_summary


class SummaryFileTests(unittest.TestCase):
    def test_open_appends_existing_file_and_never_creates_a_missing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            summary = Path(temp) / "summary.md"
            with self.assertRaises(FileNotFoundError):
                with open_summary(summary):
                    self.fail("missing summary unexpectedly opened")
            self.assertFalse(summary.exists())
            summary.write_bytes(b"earlier\n")
            with open_summary(summary) as sink:
                sink.write(b"advice\n")
            self.assertEqual(summary.read_bytes(), b"earlier\nadvice\n")

    def test_relative_paths_directories_and_symlinks_are_refused(self):
        with self.assertRaisesRegex(InputError, "absolute"):
            with open_summary(Path("relative.md")):
                self.fail("relative path opened")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with self.assertRaisesRegex(InputError, "regular"):
                with open_summary(path):
                    self.fail("directory opened")
            original = path / "original"
            original.write_text("kept", encoding="utf-8")
            link = path / "link"
            try:
                link.symlink_to(original)
            except OSError:
                self.skipTest("symlink creation not available on this system")
            with self.assertRaisesRegex(InputError, "not a link"):
                with open_summary(link):
                    self.fail("link opened")
            self.assertEqual(original.read_text(encoding="utf-8"), "kept")

    def test_summary_size_cap_preserves_the_existing_file(self):
        from refutal.summary_file import MAX_STEP_SUMMARY_BYTES, append_summary

        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "summary.md"
            path.write_bytes(b"x" * (MAX_STEP_SUMMARY_BYTES - 4))
            with open_summary(path) as sink:
                with self.assertRaisesRegex(InputError, "1 MiB"):
                    append_summary(sink, "xx")
            expected = b"x" * (MAX_STEP_SUMMARY_BYTES - 4)
            self.assertEqual(path.read_bytes(), expected)
            with open_summary(path) as sink:
                append_summary(sink, "x")
            self.assertEqual(path.read_bytes(), expected + b"\n\nx\n")

    def test_refuses_existing_config_and_other_protected_file_aliases(self):
        import os

        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "config.toml"
            source.write_text("protected", encoding="utf-8")
            with self.assertRaisesRegex(InputError, "aliases"):
                with open_summary(source, protected=(source,)):
                    self.fail("same input/output was opened")
            alias = Path(temp) / "summary"
            try:
                os.link(source, alias)
            except OSError:
                self.skipTest("hard links are not available on this system")
            with self.assertRaisesRegex(InputError, "aliases"):
                with open_summary(alias, protected=(source,)):
                    self.fail("hard-linked input was opened")
            self.assertEqual(source.read_text(encoding="utf-8"), "protected")
