import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.dashboard_model import load_run, load_runs
from refutal.evidence import Finding, findings_json
from refutal.jsonio import InputError
from refutal.runner import Violation


def saved(root, name="results.json"):
    rows = [
        Finding("bounded", "example/demo", "counterexample", 1.5, {}, "observed_trace", 2,
                Violation(1, "capacity", "too big"), None),
        Finding("steady", "example/demo", "proved", 0.5, {}, "observed_trace", 3, None, None),
    ]
    path = Path(root) / name
    path.write_text(findings_json(rows) + "\n", encoding="utf-8")
    return path


class DashboardModelTests(unittest.TestCase):
    def test_loads_saved_results_without_running_checks(self):
        with TemporaryDirectory() as tmp:
            run = load_run(saved(tmp))
        self.assertEqual(run.name, "results.json")
        self.assertEqual([row.check for row in run.findings], ["bounded", "steady"])
        self.assertEqual(run.findings[0].counterexample.step, 1)

    def test_load_runs_keeps_order_and_rejects_empty_selection(self):
        with TemporaryDirectory() as tmp:
            first, second = saved(tmp, "a.json"), saved(tmp, "b.json")
            self.assertEqual([run.name for run in load_runs([second, first])], ["b.json", "a.json"])
        with self.assertRaises(InputError):
            load_runs([])

    def test_counts_every_outcome_and_groups_by_target(self):
        with TemporaryDirectory() as tmp:
            run = load_run(saved(tmp))
        self.assertEqual(run.outcome_counts(),
                         {"proved": 1, "counterexample": 1, "error": 0, "skipped": 0})
        groups = run.by_target()
        self.assertEqual([target for target, _ in groups], ["example/demo"])
        self.assertEqual([row.check for row in groups[0][1]], ["bounded", "steady"])

    def test_filters_by_outcome_and_finds_checks_by_position(self):
        with TemporaryDirectory() as tmp:
            run = load_run(saved(tmp))
        self.assertEqual([row.check for row in run.filtered("counterexample")], ["bounded"])
        self.assertEqual(len(run.filtered(None)), 2)
        self.assertEqual(run.finding(1).check, "steady")
        with self.assertRaises(InputError):
            run.filtered("passed")
        with self.assertRaises(InputError):
            run.finding(2)

    def test_rejects_documents_that_are_not_saved_results(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "witness.json"
            path.write_text(json.dumps({"version": 1, "case": "queue"}), encoding="utf-8")
            with self.assertRaises(InputError):
                load_run(path)


if __name__ == "__main__":
    unittest.main()
