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
