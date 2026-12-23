import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from refutal.repo_tools import ToolSpec, resolve_tool


class ToolResolutionTests(unittest.TestCase):
    def test_missing_tool_advice_and_relative_paths_are_ignored(self):
        tool = ToolSpec("no-such-refutal-build-tool", "install the fixture tool")
        self.assertIsNone(resolve_tool(tool, os.pathsep.join(("", "."))))
        self.assertIn("no-such-refutal-build-tool", tool.unavailable())
        self.assertIn("install the fixture tool", tool.unavailable())

    def test_resolves_only_an_explicit_absolute_tool_location(self):
        executable = Path(sys.executable)
        with TemporaryDirectory() as temp:
            self.assertIsNone(resolve_tool(ToolSpec(executable.name, ""), temp))
        self.assertEqual(
            resolve_tool(ToolSpec(executable.name, ""), str(executable.parent)), executable,
        )
