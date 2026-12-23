import unittest

from refutal.jsonio import InputError
from refutal.repo_adapter import Language
from refutal.repo_targets import get_target, targets


class RepositoryTargetTests(unittest.TestCase):
    def test_curated_c_targets_record_local_only_build_and_test_commands(self):
        wiretap = get_target("DanielMellen-University/Wiretap")
        relic = get_target("relic")
        self.assertEqual({wiretap, relic}, {t for t in targets() if t.recipe.language == Language.C})
        self.assertEqual(wiretap.recipe.language, Language.C)
        self.assertIn("CMakeLists.txt", wiretap.recipe.markers)
        self.assertEqual(relic.recipe.build[0].declared_argv()[:5], ("cmake", "-S", "src", "-B", "build"))
        self.assertIn("--no-tests=error", wiretap.recipe.run[0].args)
        self.assertIn("runtime/c", relic.recipe.markers)

    def test_rust_targets_share_a_locked_offline_cargo_recipe(self):
        for name in ("bedrock", "ballot", "silicon"):
            with self.subTest(target=name):
                recipe = get_target(name).recipe
                self.assertEqual(recipe.language, Language.RUST)
                self.assertIn("Cargo.lock", recipe.markers)
                self.assertEqual({tool.name for tool in recipe.tools}, {"cargo", "rustc"})
                for step in (*recipe.build, *recipe.run):
                    self.assertIn("--locked", step.args)
                    self.assertIn("--offline", step.args)
                    self.assertIn("build/cargo", step.args)

    def test_monolith_is_distinct_from_c_and_has_its_native_headless_test(self):
        recipe = get_target("monolith").recipe
        self.assertEqual(recipe.language, Language.CPP)
        self.assertIn("CMakeLists.txt", recipe.markers)
        self.assertIn("--output-on-failure", recipe.run[0].args)

    def test_relic_desktop_uses_an_installed_matching_host(self):
        recipe = get_target("m0n0lith-2").recipe
        self.assertEqual(recipe.language, Language.RELIC)
        self.assertIn("shell/desktop.relic", recipe.markers)
        self.assertEqual([tool.name for tool in recipe.tools], ["relic", "cmake", "ctest"])
        self.assertIn("pinned version", recipe.tools[0].unavailable())
        self.assertEqual(len(recipe.build), 1)
        self.assertIn("-DRELIC_EXE:FILEPATH=<relic>", recipe.build[0].declared_argv())
        self.assertEqual(recipe.run[0].tool.name, "ctest")
        self.assertEqual(len(targets()), 7)

    def test_unknown_targets_are_rejected(self):
        with self.assertRaisesRegex(InputError, "unknown repository adapter target"):
            get_target("another-org/Wiretap")
