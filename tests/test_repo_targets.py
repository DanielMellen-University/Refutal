import unittest

from refutal.jsonio import InputError
from refutal.repo_adapter import Language
from refutal.repo_targets import get_target, targets


class RepositoryTargetTests(unittest.TestCase):
    def test_curated_c_targets_record_local_only_build_and_test_commands(self):
        wiretap = get_target("DanielMellen-University/Wiretap")
        relic = get_target("relic")
        self.assertEqual({wiretap, relic}, set(targets()))
        self.assertEqual(wiretap.recipe.language, Language.C)
        self.assertIn("CMakeLists.txt", wiretap.recipe.markers)
        self.assertEqual(relic.recipe.build[0].declared_argv()[:5], ("cmake", "-S", "src", "-B", "build"))
        self.assertIn("--no-tests=error", wiretap.recipe.run[0].args)
        self.assertIn("runtime/c", relic.recipe.markers)

    def test_unknown_targets_are_rejected(self):
        with self.assertRaisesRegex(InputError, "unknown repository adapter target"):
            get_target("another-org/Wiretap")
