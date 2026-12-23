from dataclasses import replace
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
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

    def check_fixture(self, key, fixture, *, env=None, target=None):
        project = FIXTURES / fixture
        env = os.environ if env is None else env
        target = get_target(key) if target is None else target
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
        # The synthetic project implements the C++ contract without downloads.
        target = replace(get_target("monolith"), unavailable=None)
        result = self.check_fixture(target.key, "cpp", target=target)
        self.assertIn("checks_cpp", result.artifacts[0].text)

    def test_native_rust_build_and_check_stay_locked_and_offline(self):
        self.require("cargo", "rustc")
        result = self.check_fixture("bedrock", "rust")
        self.assertEqual([stage.args[0] for stage in result.stages], ["build", "test"])
        self.assertIn("preserves_small_sum ... ok", result.stages[-1].output)


    def test_relic_adapter_invokes_the_preinstalled_host_contract(self):
        self.require("cmake", "ctest")
        with TemporaryDirectory() as temp:
            build = Path(temp) / "host"
            stages = (
                ("cmake", "-S", str(FIXTURES / "relic_host"), "-B", str(build), "-DCMAKE_BUILD_TYPE=Release"),
                ("cmake", "--build", str(build), "--config", "Release"),
            )
            for argv in stages:
                completed = subprocess.run(argv, capture_output=True, text=True, timeout=120, check=False)
                self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            candidates = [p for p in build.rglob("relic*") if p.name in ("relic", "relic.exe") and p.is_file()]
            self.assertEqual(len(candidates), 1, candidates)
            env = dict(os.environ)
            env["PATH"] = str(candidates[0].parent) + os.pathsep + env.get("PATH", "")
            result = self.check_fixture("m0n0lith-2", "relic", env=env)
            self.assertEqual([stage.stage for stage in result.stages], ["build", "run"])
            self.assertIn("-DRELIC_EXE:FILEPATH=<relic>", result.stages[0].args)
            self.assertIn("Using relic: <relic>", result.stages[0].output)
            self.assertIn("Relic fixture ok", result.artifacts[0].text)
            self.assertIn("<relic>", result.artifacts[0].text)
            self.assertNotIn(temp, result.artifacts[0].text)
            self.assertIn("SHA-256 refer to raw bytes", result.artifacts[0].note)

    def test_relic_fixture_with_actual_host_when_explicitly_requested(self):
        if os.environ.get("REFUTAL_TEST_REAL_RELIC") != "1":
            self.skipTest("set REFUTAL_TEST_REAL_RELIC=1 with a trusted Relic host on PATH")
        self.require("cmake", "ctest", "relic")
        result = self.check_fixture("m0n0lith-2", "relic")
        self.assertIn("Relic fixture ok", result.artifacts[0].text)
