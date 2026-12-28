from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.explain_file import open_evidence
from refutal.jsonio import InputError


class ExplainFileTests(unittest.TestCase):
    def test_read_selection_is_bounded_and_does_not_echo_raw_json_errors(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "result.json"
            path.write_bytes(b'{"case":"queue"}')
            with open_evidence(path) as evidence:
                self.assertEqual(evidence.read(), {"case": "queue"})
                with patch("refutal.explain_file.MAX_DOCUMENT_BYTES", 4):
                    with self.assertRaisesRegex(InputError, "limit"):
                        evidence.read()
            path.write_bytes(b'{"private":1,"private":2}')
            with open_evidence(path) as evidence:
                with self.assertRaisesRegex(InputError, "^invalid saved result JSON$"):
                    evidence.read()

    def test_symlink_input_is_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target, link = root / "result.json", root / "link.json"
            target.write_text("{}", encoding="utf-8")
            try:
                link.symlink_to(target)
            except (NotImplementedError, OSError):
                self.skipTest("symlinks are not available on this runner")
            with open_evidence(link) as evidence:
                with self.assertRaisesRegex(InputError, "not a link"):
                    evidence.read()

    def test_save_stays_next_to_input_and_never_overwrites(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "result.json"
            path.write_bytes(b"{}")
            sibling = path.with_name("result.json.explanation.txt")
            with open_evidence(path) as evidence:
                evidence.save(b"safe\n")
                self.assertEqual(sibling.read_bytes(), b"safe\n")
                with self.assertRaisesRegex(InputError, "already exists"):
                    evidence.save(b"replacement")
            self.assertEqual(path.read_bytes(), b"{}")
            self.assertEqual(sibling.read_bytes(), b"safe\n")

    def test_exclusive_sidecar_does_not_follow_an_existing_link(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path, other = root / "result.json", root / "unrelated.txt"
            path.write_bytes(b"{}")
            other.write_bytes(b"untouched")
            sibling = path.with_name("result.json.explanation.txt")
            try:
                sibling.symlink_to(other)
            except (NotImplementedError, OSError):
                self.skipTest("symlinks are not available on this runner")
            with open_evidence(path) as evidence:
                with self.assertRaisesRegex(InputError, "already exists"):
                    evidence.save(b"replacement")
            self.assertEqual(other.read_bytes(), b"untouched")

    def test_directory_link_is_rejected_before_sibling_creation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            real, aliased = root / "owned", root / "alias"
            real.mkdir()
            (real / "result.json").write_bytes(b"{}")
            try:
                aliased.symlink_to(real, target_is_directory=True)
            except (NotImplementedError, OSError):
                self.skipTest("directory symlinks are not available on this runner")
            with self.assertRaisesRegex(InputError, "must not use a link"):
                with open_evidence(aliased / "result.json"):
                    self.fail("link was accepted")
            self.assertFalse((real / "result.json.explanation.txt").exists())

    def test_owned_temp_path_needs_no_canonical_spelling(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.json"
            path.write_bytes(b"{}")
            with open_evidence(path) as evidence:
                self.assertEqual(evidence.read(), {})
                evidence.save(b"safe\n")
            self.assertEqual(path.with_name(path.name + ".explanation.txt").read_bytes(), b"safe\n")

    def test_real_reparse_metadata_is_not_a_portable_directory_alias(self):
        import stat
        from types import SimpleNamespace
        from refutal.explain_file import _directory_identity

        ordinary = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0)
        reparse = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)
        with (
            patch("refutal.explain_file._REPARSE", 0x400),
            patch.object(Path, "lstat", return_value=ordinary),
        ):
            self.assertIs(_directory_identity(Path.cwd()), ordinary)
        with (
            patch("refutal.explain_file._REPARSE", 0x400),
            patch.object(Path, "lstat", return_value=reparse),
        ):
            with self.assertRaisesRegex(InputError, "must not use a link"):
                _directory_identity(Path.cwd())
