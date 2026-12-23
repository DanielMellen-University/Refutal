from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.jsonio import InputError
from refutal.repo_paths import local_target, safe_parts


class RepositoryPathTests(unittest.TestCase):
    def test_local_target_stays_under_explicit_root(self):
        with TemporaryDirectory() as temp:
            workspace = Path(temp).resolve()
            project = workspace / "example"
            project.mkdir()
            self.assertEqual(local_target(workspace, "example"), project)
            self.assertEqual(local_target(project, "."), project)
            with self.assertRaisesRegex(InputError, "unavailable"):
                local_target(workspace, "missing")

    def test_absolute_drive_traversal_and_nonportable_paths_rejected(self):
        for value in ("/etc", "../x", "C:/Users", "x/../../z", "x\\y", "x//y", "x:ads", "x."):
            with self.subTest(path=value), self.assertRaisesRegex(InputError, "portable relative"):
                safe_parts(value)

    def test_linked_boundary_and_linked_target_are_rejected(self):
        with TemporaryDirectory() as temp:
            workspace = Path(temp).resolve()
            real = workspace / "real"
            real.mkdir()
            link = workspace / "link"
            try:
                link.symlink_to(real, target_is_directory=True)
            except OSError:
                self.skipTest("this host does not allow test-created directory symlinks")
            with self.assertRaisesRegex(InputError, "real directory"):
                local_target(link, ".")
            with self.assertRaisesRegex(InputError, "symbolic links"):
                local_target(workspace, "link")
