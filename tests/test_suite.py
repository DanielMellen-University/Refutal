import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.suite import run_manifest


def make_case(name, trace="trace.json"):
    return {
        "name": name, "adapter": "trace", "trace": trace,
        "checks": [{"name": "queue-capacity", "field": "size", "rule": "integer_range", "minimum": 0, "maximum": 3}],
    }


class SuiteTests(unittest.TestCase):
    def test_case_error_is_not_an_invariant_failure_and_does_not_abort(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.json").write_text('[{"size": 2}, {"size": 4}]', encoding="utf-8")
            path = root / "manifest.json"
            path.write_text(json.dumps({"version": 1, "cases": [make_case("missing", "missing.json"), make_case("violation")]}), encoding="utf-8")
            results = run_manifest(path).results
        self.assertEqual([item.status for item in results], ["error", "fail"])
        self.assertIn("missing.json", results[0].reason)
        self.assertEqual(results[1].violation.step, 1)

    def test_skipped_and_planned_adapters_never_open_trace_or_run_tool(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            skipped = {**make_case("disabled", "missing.json"), "skip": "not relevant on this run"}
            planned = {"name": "proof", "adapter": "cbmc"}
            path.write_text(json.dumps({"version": 1, "cases": [skipped, planned]}), encoding="utf-8")
            results = run_manifest(path).results
        self.assertEqual([item.status for item in results], ["skip", "unavailable"])
        self.assertEqual(results[0].reason, "not relevant on this run")
        self.assertIn("not implemented", results[1].reason)

    def test_only_first_failing_case_becomes_witness(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "trace.json").write_text('[{"size": 4}]', encoding="utf-8")
            path = root / "manifest.json"
            path.write_text(json.dumps({"version": 1, "cases": [make_case("first"), make_case("second")]}), encoding="utf-8")
            self.assertIsNone(run_manifest(path).witness)
            run = run_manifest(path, collect_witness=True)
        self.assertEqual(run.witness["case"], "first")
        self.assertEqual([item.status for item in run.results], ["fail", "fail"])
