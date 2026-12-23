import os
from pathlib import Path
import shutil
import unittest

from refutal.repo_run import check_target, inspect_target
from refutal.repo_targets import get_target

FIXTURES = Path(__file__).resolve().parent / "repo_fixtures"


class NativeFixtures(unittest.TestCase):
    def require(self, *names):
        missing = [name for name in names if shutil.which(name) is None]
        if missing:
            reason = "fixture tools unavailable: " + ", ".join(missing)
            if os.environ.get("REFUTAL_REQUIRE_NATIVE_FIXTURES") == "1":
                self.fail(reason)
            self.skipTest(reason)

    def check_fixture(self, key, fixture, *, env=None):
        project = FIXTURES / fixture
        env = os.environ if env is None else env
        target = get_target(key)
        before = inspect_target(target, project, ".", env.get("PATH", ""))
        self.assertEqual(before.missing, ())
        result = check_target(target, project, ".", before.source.sha256, env)
        self.assertEqual(result.outcome, "passed", result)
        self.assertTrue(result.stages)
        self.assertEqual(before.source, inspect_target(target, project, ".", env.get("PATH", "")).source)
        self.assertFalse((project / "build").exists())
        self.assertFalse((project / "target").exists())
        return result

    def test_native_c_build_runs_ctest_and_collects_test_log(self):
        self.require("cmake", "ctest")
        result = self.check_fixture("wiretap", "c")
        self.assertEqual([stage.stage for stage in result.stages], ["build", "build", "run"])
        self.assertIn("checks_c", result.artifacts[0].text)

    def test_native_cpp_build_registers_and_runs_the_headless_test(self):
        self.require("cmake", "ctest")
        result = self.check_fixture("monolith", "cpp")
        self.assertIn("checks_cpp", result.artifacts[0].text)

    def test_native_rust_build_and_check_stay_locked_and_offline(self):
        self.require("cargo")
        result = self.check_fixture("bedrock", "rust")
        self.assertEqual([stage.args[0] for stage in result.stages], ["build", "test"])
        self.assertIn("preserves_small_sum ... ok", result.stages[-1].output)
