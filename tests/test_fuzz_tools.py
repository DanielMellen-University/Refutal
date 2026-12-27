import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_model import parse_fuzz_model
from refutal.fuzz_tools import find_tool, select_tools


def fake_tools(directory, *names):
    for name in names:
        path = Path(directory) / (name + (".exe" if os.name == "nt" else ""))
        path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        path.chmod(0o755)


def model(language="c", engine="auto", source=None):
    source = source or {"c": "h.c", "cpp": "h.cpp", "rust": "h.rs", "python": "h.py"}[language]
    return parse_fuzz_model({"source": source, "sha256": "c" * 64, "language": language, "engine": engine})


class FuzzToolsTests(unittest.TestCase):
    def test_python_builtin_uses_running_interpreter(self):
        with TemporaryDirectory() as tmp:
            tools = select_tools(model("python"), Path(tmp), {"PATH": ""})
        self.assertEqual(tools.engine, "builtin")
        self.assertEqual(tools.python, Path(sys.executable).resolve())

    def test_auto_prefers_libfuzzer_for_c_when_clang_exists(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as tools_dir:
            fake_tools(tools_dir, "clang", "gcc")
            tools = select_tools(model("c"), Path(tmp), {"PATH": tools_dir})
        self.assertEqual(tools.engine, "libfuzzer")
        self.assertEqual(tools.compiler.name.lower().removesuffix(".exe"), "clang")

    def test_auto_falls_back_to_builtin_compiler(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as tools_dir:
            fake_tools(tools_dir, "cl" if os.name == "nt" else "gcc")
            tools = select_tools(model("c"), Path(tmp), {"PATH": tools_dir})
            missing = select_tools(model("rust"), Path(tmp), {"PATH": tools_dir})
        self.assertEqual(tools.engine, "builtin")
        self.assertIsNone(tools.missing)
        self.assertEqual(missing.engine, "builtin")
        self.assertIn("no rust compiler", missing.missing)

    def test_requested_missing_engines_report_reason(self):
        with TemporaryDirectory() as tmp:
            afl = select_tools(model("c", "afl"), Path(tmp), {"PATH": ""})
            cargo = select_tools(model("rust", "cargo-fuzz"), Path(tmp), {"PATH": ""})
            libfuzzer = select_tools(model("cpp", "libfuzzer"), Path(tmp), {"PATH": ""})
        self.assertIn("AFL++", afl.missing)
        self.assertIn("cargo-fuzz", cargo.missing)
        self.assertIn("clang++", libfuzzer.missing)

    def test_afl_and_cargo_fuzz_are_selected_when_present(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as tools_dir:
            fake_tools(tools_dir, "afl-fuzz", "afl-tmin", "afl-cc", "cargo-fuzz", "cargo")
            afl = select_tools(model("c", "afl"), Path(tmp), {"PATH": tools_dir})
            auto = select_tools(model("rust"), Path(tmp), {"PATH": tools_dir})
        self.assertIsNone(afl.missing)
        self.assertIsNotNone(afl.minimizer)
        self.assertEqual(auto.engine, "cargo-fuzz")

    def test_tools_inside_the_harness_directory_are_ignored(self):
        with TemporaryDirectory() as tmp:
            fake_tools(tmp, "clang")
            self.assertIsNone(find_tool("clang", Path(tmp), tmp))
