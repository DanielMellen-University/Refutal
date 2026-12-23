from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.cbmc_model import parse_cbmc_model
from refutal.cbmc_run import run_cbmc
from refutal.cbmc_witness import replay_cbmc
from refutal.repo_process import ProcessResult

from test_cbmc_output import PROPERTY_ROW, transcript
from test_cbmc_trace import TRACE


class CbmcRunTests(unittest.TestCase):
    def exercise(self, process=None):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "refutal.toml"
            model = parse_cbmc_model({"source": "safe.c", "sha256": "a" * 64})
            with patch("refutal.cbmc_run.find_cbmc", return_value=Path("/tool/cbmc") if process else None), patch(
                "refutal.cbmc_run.invoke_cbmc", return_value=process,
            ) as invoke:
                result = run_cbmc(config, "bounded", model, {}, collect_witness=True)
            self.assertEqual(invoke.call_count, int(process is not None))
            return result

    def test_success_and_counterexample_normalize_to_refutal_results(self):
        result, witness, version, note = self.exercise(ProcessResult((), 0, None, transcript([PROPERTY_ROW])))
        self.assertEqual(result.status, "pass")
        self.assertIsNone(witness)
        self.assertEqual(version, "CBMC 6.0.0")
        result, witness, version, note = self.exercise(ProcessResult((), 10, None, transcript([
            {**PROPERTY_ROW, "status": "FAILURE", "trace": TRACE},
        ], "failure")))
        self.assertEqual(result.status, "fail")
        self.assertEqual(replay_cbmc(witness), result)
        self.assertEqual(version, "CBMC 6.0.0")

    def test_missing_tool_and_process_errors_do_not_create_witnesses(self):
        missing, witness, _, _ = self.exercise()
        self.assertEqual(missing.status, "skip")
        self.assertIn("install CBMC", missing.reason)
        self.assertIsNone(witness)
        for process in (
            ProcessResult((), None, "could not start", ""),
            ProcessResult((), -9, "command timed out", ""),
            ProcessResult((), 10, None, "{}"),
        ):
            result, witness, version, note = self.exercise(process)
            self.assertEqual(result.status, "error")
            self.assertIsNone(witness)
            self.assertIsNone(version)
            self.assertIsNone(note)

    def test_incomplete_scope_is_separate_from_replayable_result(self):
        result, witness, _, note = self.exercise(ProcessResult((), 10, None, transcript([
            {**PROPERTY_ROW, "property": "other.unwind.0", "status": "FAILURE"},
            {**PROPERTY_ROW, "status": "FAILURE", "trace": TRACE},
        ], "failure")))
        self.assertEqual(result.status, "fail")
        self.assertIn("verification is incomplete", note)
        self.assertEqual(replay_cbmc(witness), result)
        self.assertNotIn("incomplete", result.reason)
