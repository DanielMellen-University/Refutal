import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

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


    def test_windows_tool_resolution_looks_for_native_executable_not_batch(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "demo.cmd").write_bytes(b"no")
            exe = path / "demo.exe"
            exe.write_bytes(b"native discovery fixture")
            exe.chmod(0o700)
            with patch("refutal.repo_tools._WINDOWS_NATIVE_TOOLS", True):
                self.assertEqual(resolve_tool(ToolSpec("demo", ""), temp), exe)
                self.assertIsNone(resolve_tool(ToolSpec("demo.cmd", ""), temp))
