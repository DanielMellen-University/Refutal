from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.jsonio import InputError
from refutal.repo_snapshot import inventory, pin_tree, read_entry


class InventoryTests(unittest.TestCase):
    def test_skips_git_and_generated_or_private_entries_and_orders_paths(self):
        with TemporaryDirectory() as temp:
            source = Path(temp)
            for name in ("z.txt", "a.txt", ".env", "private.pem"):
                (source / name).write_text(name, encoding="utf-8")
            for name in (".git", "build", "target", "src"):
                (source / name).mkdir()
                (source / name / "value.txt").touch()
            entries = inventory(source)
            self.assertEqual([entry.relative for entry in entries], ["a.txt", "src", "src/value.txt", "z.txt"])
            self.assertTrue(entries[1].directory)

    def test_bounds_entries_and_file_bytes(self):
        with TemporaryDirectory() as temp:
            source = Path(temp)
            (source / "readme").write_text("1234", encoding="utf-8")
            (source / "src").mkdir()
            with patch("refutal.repo_snapshot.MAX_ENTRIES", 1):
                with self.assertRaisesRegex(InputError, "entry limit"):
                    inventory(source)
            with patch("refutal.repo_snapshot.MAX_FILE_BYTES", 3):
                with self.assertRaisesRegex(InputError, "byte limit"):
                    inventory(source)

    def test_visible_links_are_rejected_not_followed(self):
        with TemporaryDirectory() as temp:
            outer = Path(temp)
            source = outer / "source"
            source.mkdir()
            outside = outer / "private.txt"
            outside.write_text("not source", encoding="utf-8")
            try:
                (source / "shortcut.txt").symlink_to(outside)
            except OSError:
                self.skipTest("this host does not allow test-created symlinks")
            with self.assertRaisesRegex(InputError, "symbolic links"):
                inventory(source)


    def test_inventory_identity_is_rechecked_before_read(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "value").write_bytes(b"stable")
            entry = inventory(root)[0]
            with read_entry(root, entry) as source:
                self.assertEqual(source.read(), b"stable")
            (root / "value").write_bytes(b"changed value")
            with self.assertRaisesRegex(InputError, "changed during snapshot"):
                with read_entry(root, entry):
                    self.fail("a changed source reached the reader")


    def test_pin_matches_private_copy_and_detects_content_or_path_change(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            src, dst = root / "src", root / "dst"
            src.mkdir()
            dst.mkdir()
            (src / "values").mkdir()
            sample = src / "values" / "seed.txt"
            sample.write_bytes(b"fixed")
            first = pin_tree(src, dst)
            self.assertEqual(first, pin_tree(dst))
            self.assertEqual(first.files, 1)
            self.assertEqual(first.bytes, 5)
            self.assertEqual((dst / "values" / "seed.txt").read_bytes(), b"fixed")
            sample.write_bytes(b"other")
            self.assertNotEqual(first.sha256, pin_tree(src).sha256)
            sample.write_bytes(b"fixed")
            sample.rename(sample.with_name("renamed.txt"))
            self.assertNotEqual(first.sha256, pin_tree(src).sha256)
