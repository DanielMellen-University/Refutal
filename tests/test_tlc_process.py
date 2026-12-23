from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.repo_process import ProcessResult
from refutal.tlc_install import InstalledTlc
from refutal.tlc_process import invoke_tlc
from refutal.tlc_source import TlcSource

from test_tlc_source import model_for


class TlcProcessTests(unittest.TestCase):
    def test_exact_reviewed_snapshots_and_flags_in_clean_scratch(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            root, tools = base / "source", base / "tools"
            root.mkdir()
            tools.mkdir()
            spec, config = b"---- MODULE Toy ----\n====", b"SPECIFICATION Spec"
            installed = InstalledTlc(tools / "java.exe", b"fixture JAR", "a" * 64)
            inherited = {
                "TMPDIR": str(base), "TEMP": str(base), "JAVA_TOOL_OPTIONS": "ignored",
                "_JAVA_OPTIONS": "ignored", "JDK_JAVA_OPTIONS": "ignored", "CLASSPATH": "ignored",
                "TLA_LIBRARY": "ignored", "GITHUB_TOKEN": "never forwarded",
            }
            dirs = []

            def execute(argv, cwd, env, timeout):
                dirs.append(cwd)
                self.assertFalse(cwd.is_relative_to(root))
                self.assertEqual((cwd / "Toy.tla").read_bytes(), spec)
                self.assertEqual((cwd / "Safe.cfg").read_bytes(), config)
                self.assertEqual((cwd / "tla2tools.jar").read_bytes(), installed.jar)
                self.assertEqual(argv[0], str(installed.java))
                self.assertEqual(argv[argv.index("-cp") + 1], str(cwd / "tla2tools.jar"))
                self.assertEqual(argv[-3:], ("-config", "Safe.cfg", "Toy.tla"))
                self.assertEqual(argv[argv.index("-workers") + 1], "1")
                self.assertIn("-tool", argv)
                self.assertIn("-Dutil.ExecutionStatisticsCollector.id=NO_STATISTICS", argv)
                self.assertEqual((Path(env["HOME"]) / ".tlaplus" / "esc.txt").read_bytes(), b"NO_STATISTICS\n")
                self.assertNotIn("-continue", argv)
                self.assertEqual(timeout, 30)
                for key in inherited.keys() - {"TMPDIR", "TEMP"}:
                    self.assertNotIn(key, env)
                self.assertEqual(Path(env["TMPDIR"]).parent, cwd)
                return ProcessResult(argv, 0, None, "fixed test output")

            with patch("refutal.tlc_process.execute", side_effect=execute):
                actual = invoke_tlc(root, model_for(spec, config), TlcSource(spec, config), installed, inherited)
            self.assertEqual(actual.output, "fixed test output")
            self.assertFalse(dirs[0].exists())
            self.assertEqual(list(root.iterdir()), [])
