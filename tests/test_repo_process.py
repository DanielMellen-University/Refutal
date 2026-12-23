import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.repo_process import build_environment, execute, external_search_path, job_base


class BuildEnvironmentTests(unittest.TestCase):
    def test_no_relative_or_target_directories_in_tool_search_path(self):
        with TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            target, tools = base / "source", base / "tools"
            target.mkdir()
            tools.mkdir()
            (target / "bin").mkdir()
            raw = os.pathsep.join((".", "", str(target / "bin"), str(tools), str(tools)))
            self.assertEqual(external_search_path(raw, target), str(tools))

    def test_explicit_temp_root_under_source_is_never_selected(self):
        with TemporaryDirectory() as temp:
            base = Path(temp).resolve()
            source, outside = base / "source", base / "outside"
            source.mkdir()
            outside.mkdir()
            (source / "tmp").mkdir()
            chosen = job_base(source, {"TMPDIR": str(source / "tmp"), "TEMP": str(outside)})
            self.assertEqual(chosen, outside)
            self.assertEqual(list((source / "tmp").iterdir()), [])

    def test_no_inherited_home_or_secrets_in_child_environment(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            env = build_environment(root, "reviewed-tools", {
                "GITHUB_TOKEN": "secret", "HOME": "other", "CARGO_HOME": "secrets", "PATHEXT": ".EXE",
            })
            self.assertNotIn("GITHUB_TOKEN", env)
            self.assertEqual(env["PATH"], "reviewed-tools")
            self.assertEqual(env["HOME"], str(root / "home"))
            self.assertEqual(env["CARGO_HOME"], str(root / "cargo-home"))
            self.assertEqual(env["CARGO_NET_OFFLINE"], "true")
            self.assertEqual(env["PATHEXT"], ".EXE")


class ExecutionTests(unittest.TestCase):
    def test_fixed_arguments_are_not_interpreted_by_a_shell(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            env = build_environment(root, os.defpath, os.environ)
            result = execute(
                (sys.executable, "-c", "import sys; print(sys.argv[1])", "& source with spaces"),
                root, env, 10,
            )
            self.assertEqual(result.exit_code, 0, result)
            self.assertIsNone(result.message)
            self.assertEqual(result.output.strip(), "& source with spaces")

    def test_unresolved_relative_tools_are_not_run(self):
        result = execute(("not-absolute",), Path.cwd(), {}, 1)
        self.assertIsNone(result.exit_code)
        self.assertIn("absolute resolved tool", result.message)


    def test_timeout_and_output_cap_are_reported_as_operational_errors(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            env = build_environment(root, os.defpath, os.environ)
            slow = execute((sys.executable, "-c", "import time; time.sleep(4)"), root, env, 0.1)
            self.assertIn("timed out", slow.message)
            with patch("refutal.repo_process.MAX_OUTPUT_BYTES", 32):
                loud = execute((sys.executable, "-c", "print('x' * 4096)"), root, env, 10)
            self.assertIn("output limit", loud.message)
            self.assertEqual(len(loud.output), 32)
