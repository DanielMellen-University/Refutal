from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.repo_process import ProcessResult
from refutal.tlc_install import InstalledTlc
from refutal.tlc_run import run_tlc

from test_tlc_frames import frame
from test_tlc_source import model_for


VERSION = frame(2262, 0, "TLC2 Version fixture")
START = VERSION + frame(2187, 0, "Running breadth-first model checking")
DONE = frame(2186, 0, "Finished")
PASS = START + frame(2193, 0, "Model checking completed. No error has been found.") + frame(
    2199, 0, "1 states generated, 1 distinct states found, 0 states left on queue.",
) + DONE
FAIL = START + frame(2110, 1, "Invariant Safe is violated.") + frame(
    2121, 1, "The behavior up to this point is:",
) + frame(2217, 4, "1: <Initial>\nx = 0") + frame(2217, 4, "2: <Next>\nx = 1") + DONE


class TlcRunTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.config = root / "refutal.toml"
        spec, cfg = b"---- MODULE Toy ----\n====", b"SPECIFICATION Spec"
        (root / "Toy.tla").write_bytes(spec)
        (root / "Safe.cfg").write_bytes(cfg)
        self.model = model_for(spec, cfg)
        self.installed = InstalledTlc(root / "not-executed", b"jar", "a" * 64)

    def run_fixture(self, transcript, code, message=None):
        with (
            patch("refutal.tlc_run.find_tlc", return_value=self.installed),
            patch("refutal.tlc_run.invoke_tlc", return_value=ProcessResult((), code, message, transcript)),
        ):
            return run_tlc(self.config, "toy", self.model, {})

    def test_complete_model_pass_and_failed_invariant(self):
        passed = self.run_fixture(PASS, 0)
        self.assertEqual(passed.result.status, "pass")
        self.assertIn("1 distinct", passed.result.reason)
        self.assertEqual(passed.program, "TLC2 Version fixture")
        failed = self.run_fixture(FAIL, 12)
        self.assertEqual((failed.result.status, failed.result.inspected_steps), ("fail", 2))
        self.assertEqual(failed.result.violation.invariant, "Safe")
        self.assertEqual(failed.jar_sha256, "a" * 64)

    def test_missing_tools_and_timeout_never_report_a_proof(self):
        self.assertEqual(run_tlc(self.config, "toy", self.model, {}).result.status, "skip")
        timed_out = self.run_fixture(PASS, None, "command timed out")
        self.assertEqual(timed_out.result.status, "skip")
        self.assertIn("no proof", timed_out.result.reason)
        self.assertEqual(self.run_fixture(PASS, None, "command exceeded the output limit").result.status, "error")

    def test_digest_change_stops_before_launch(self):
        (self.config.parent / "Safe.cfg").write_text("changed", encoding="utf-8")
        with patch("refutal.tlc_run.find_tlc", return_value=self.installed), patch("refutal.tlc_run.invoke_tlc") as invoke:
            failed = run_tlc(self.config, "toy", self.model, {})
        self.assertEqual(failed.result.status, "error")
        invoke.assert_not_called()

    def test_missing_banner_or_status_disagreement_are_errors(self):
        self.assertEqual(self.run_fixture(PASS.removeprefix(VERSION), 0).result.status, "error")
        self.assertEqual(self.run_fixture(FAIL, 0).result.status, "error")
