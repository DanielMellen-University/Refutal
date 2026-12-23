import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_cbmc_witness import captured
from test_cli import invoke


class CbmcCliTests(unittest.TestCase):
    def test_replay_and_explain_use_saved_c_evidence_without_invocation(self):
        result, record = captured()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "witness.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            replayed = invoke("replay", path, "--json")
            explained = invoke("explain", path)
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            self.assertEqual(json.loads(replayed.stdout)["results"], [result.result.as_dict()])
            self.assertEqual(explained.returncode, 0, explained.stderr)
            self.assertIn("harness.c:7", explained.stdout)
            self.assertIn("step 2", explained.stdout)

    def test_configured_cli_can_skip_or_save_and_replay_normalized_solver_results(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        from refutal.cli import main
        from refutal.repo_process import ProcessResult
        from test_cbmc_fixtures import CONFIG
        from test_cbmc_output import PROPERTY_ROW, transcript
        from test_cbmc_trace import TRACE

        solver_doc = transcript([
            {**PROPERTY_ROW, "property": "other.unwind.0", "status": "FAILURE"},
            {**PROPERTY_ROW, "status": "FAILURE", "trace": TRACE},
        ], "failure")
        args = ["run", "--config", str(CONFIG), "--check", "sample-fail", "--strict", "--json"]
        with TemporaryDirectory() as directory:
            witness = Path(directory) / "counterexample.json"
            report = Path(directory) / "report.json"
            args.extend(["--witness", str(witness), "--output", str(report)])
            with patch("refutal.cbmc_run.find_cbmc", return_value=None), patch("refutal.cbmc_run.invoke_cbmc") as run:
                sink = StringIO()
                with redirect_stdout(sink):
                    self.assertEqual(main(args + ["--allow-cbmc"]), 0)
                skipped, = json.loads(sink.getvalue())["results"]
                self.assertIn("missing tool", skipped["reason"])
                self.assertEqual(skipped["scope"], "not_run")
                self.assertFalse(witness.exists())
                run.assert_not_called()
            report.unlink()
            with patch("refutal.cbmc_run.find_cbmc", return_value=Path("/tools/cbmc")), patch(
                "refutal.cbmc_run.invoke_cbmc", return_value=ProcessResult((), 10, None, solver_doc),
            ) as run:
                sink = StringIO()
                with redirect_stdout(sink):
                    self.assertEqual(main(args), 0)
                self.assertIn("--allow-cbmc", json.loads(sink.getvalue())["results"][0]["reason"])
                self.assertFalse(witness.exists())
                run.assert_not_called()
                report.unlink()
                sink = StringIO()
                with redirect_stdout(sink):
                    self.assertEqual(main(args + ["--allow-cbmc"]), 1)
                run.assert_called_once()
            decoded = json.loads(sink.getvalue())
            self.assertEqual(json.loads(report.read_text(encoding="utf-8")), decoded)
            self.assertEqual(decoded["results"][0]["outcome"], "counterexample")
            self.assertIn("verification is incomplete", decoded["results"][0]["reason"])
            explained = invoke("explain", report)
            self.assertIn("verification is incomplete", explained.stdout)
            replayed = invoke("replay", witness, "--json")
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            self.assertEqual(json.loads(replayed.stdout)["results"][0]["violation"],
                             decoded["results"][0]["counterexample"])
