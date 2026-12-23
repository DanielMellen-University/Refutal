import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.repo_artifacts import collect


class ArtifactTests(unittest.TestCase):
    def test_collects_only_declared_small_artifact_with_hash(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            data = b"log output"
            (root / "check.log").write_bytes(data)
            (root / "not-selected.log").write_bytes(b"unrelated")
            result = collect(root, ("check.log", "absent.log"))
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0].path, "check.log")
            self.assertEqual(result[0].sha256, hashlib.sha256(data).hexdigest())
            self.assertEqual(result[0].text, "log output")
            with patch("refutal.repo_artifacts.MAX_ARTIFACT_BYTES", 4):
                self.assertIn("exceeds", collect(root, ("check.log",))[0].note)

    def test_linked_artifact_is_not_followed(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / "job"
            root.mkdir()
            outside = base / "private.txt"
            outside.write_bytes(b"private")
            try:
                (root / "result").symlink_to(outside)
            except OSError:
                self.skipTest("this host does not allow test-created symlinks")
            result = collect(root, ("result",))[0]
            self.assertIsNone(result.text)
            self.assertIn("not readable", result.note)
