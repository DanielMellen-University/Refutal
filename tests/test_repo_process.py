import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.repo_process import build_environment, external_search_path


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
