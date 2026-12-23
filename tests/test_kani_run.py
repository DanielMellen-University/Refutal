from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.kani_model import parse_kani_model
from refutal.kani_process import KaniCapture
from refutal.kani_run import run_kani
from refutal.kani_witness import replay_kani
from refutal.repo_process import ProcessResult

from test_kani_concrete import printed
from test_kani_properties import failed_property, property_export
from test_kani_verdict import SUCCESS


class KaniRunTests(unittest.TestCase):
    def test_opted_in_pinned_harnesses_get_distinct_invocations_and_results(self):
        model = parse_kani_model({"source": "fixture.rs", "sha256": "a" * 64})
        src = "#[kani::proof] fn pass_case() {} #[kani::proof] fn fail_case() {}"

        def tool(root, source, name, opts, installed, inherited):
            self.assertEqual(source, src)
            if name == "pass_case":
                return KaniCapture(ProcessResult((), 0, None, SUCCESS.replace("check_sample", name)), property_export(name))
            return KaniCapture(ProcessResult((), 1, None, printed(name)),
                               property_export(name, failures=(failed_property(name),), concrete=True))

        with TemporaryDirectory() as temp, patch("refutal.kani_run.find_kani", return_value=object()), patch(
            "refutal.kani_run.read_kani_source", return_value=src,
        ), patch("refutal.kani_run.invoke_kani", side_effect=tool) as invoked:
            rows = run_kani(Path(temp) / "refutal.toml", "rust-config", model, {}, collect_witness=True)
        self.assertEqual(invoked.call_count, 2)
        self.assertEqual([r.result.name for r in rows], ["rust-config::pass_case", "rust-config::fail_case"])
        self.assertEqual([r.result.status for r in rows], ["pass", "fail"])
        self.assertEqual(rows[1].witness["bytes"], [[3, 0]])
        result, rendered = replay_kani(rows[1].witness)
        self.assertEqual(result.violation, rows[1].result.violation)
        self.assertIn("fail_case);", rendered)

    def test_missing_tools_skip_before_source_access_and_pass_cannot_lie(self):
        model = parse_kani_model({"source": "fixture.rs", "sha256": "a" * 64})
        with TemporaryDirectory() as temp, patch("refutal.kani_run.find_kani", return_value=None), patch(
            "refutal.kani_run.read_kani_source",
        ) as read:
            row, = run_kani(Path(temp) / "refutal.toml", "rust-config", model, {}, collect_witness=True)
            read.assert_not_called()
        self.assertEqual(row.result.status, "skip")
        self.assertIn("missing preinstalled Linux Kani", row.result.reason)
        self.assertIsNone(row.witness)
