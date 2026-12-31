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
                Violation(1, "capacity", "expected integer 'size' in [0, 1], got 2"), None),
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

    def test_associates_saved_witness_with_its_counterexample(self):
        with TemporaryDirectory() as tmp:
            witness = Path(tmp) / "witness.json"
            document = {
                "version": 1, "case": "bounded",
                "checks": [{"name": "capacity", "field": "size", "rule": "integer_range",
                            "minimum": 0, "maximum": 1}],
                "states": [{"size": 1}, {"size": 2}],
                "violation": {"step": 1, "invariant": "capacity", "detail": "expected integer 'size' in [0, 1], got 2"},
            }
            # The fixture must be a witness replay actually accepts, so a
            # wrong check, state, or detail fails here instead of attaching.
            from refutal.witness import replay
            self.assertEqual(replay(document).violation.detail, "expected integer 'size' in [0, 1], got 2")
            witness.write_text(json.dumps(document), encoding="utf-8")
            runs = load_runs([witness, saved(tmp)])
        self.assertEqual(len(runs), 1)
        attached = runs[0].witness_for(0)
        self.assertIsNotNone(attached)
        self.assertEqual(attached.name, "witness.json")
        sentences = [step.sentence for step in attached.explanation.steps]
        self.assertIn("The trace recorded state 0 with 1 field.", sentences)
        self.assertIn("The trace recorded state 1 with 1 field.", sentences)
        self.assertIsNone(runs[0].witness_for(1))

    def test_loads_witness_with_10000_states_without_refusing_run(self):
        detail = "expected integer 'size' in [0, 9998], got 9999"
        rows = [Finding("bounded", "example/demo", "counterexample", 1.5, {},
                        "observed_trace", 10_000,
                        Violation(9_999, "capacity", detail), None)]
        with TemporaryDirectory() as tmp:
            results = Path(tmp) / "results.json"
            results.write_text(findings_json(rows) + "\n", encoding="utf-8")
            witness = Path(tmp) / "witness.json"
            witness.write_text(json.dumps({
                "version": 1, "case": "bounded",
                "checks": [{"name": "capacity", "field": "size",
                            "rule": "integer_range", "minimum": 0, "maximum": 9998}],
                "states": [{"size": index} for index in range(10_000)],
                "violation": {"step": 9_999, "invariant": "capacity", "detail": detail},
            }), encoding="utf-8")
            runs = load_runs([results, witness])
        attached = runs[0].witness_for(0)
        self.assertIsNotNone(attached)
        sentences = [step.sentence for step in attached.explanation.steps]
        self.assertIn("9744 recorded states in between are omitted from this preview.",
                      sentences)
        self.assertIn("failed at recorded step 9999", sentences[-1])

    def test_refuses_unmatched_ambiguous_and_duplicate_witnesses(self):
        def witness_file(root, name="witness.json", detail="expected integer 'size' in [0, 1], got 2"):
            path = Path(root) / name
            path.write_text(json.dumps({
                "version": 1, "case": "bounded", "checks": [],
                "states": [{"size": 1}, {"size": 2}],
                "violation": {"step": 1, "invariant": "capacity", "detail": detail},
            }), encoding="utf-8")
            return path
        with TemporaryDirectory() as tmp:
            with self.assertRaises(InputError):
                load_runs([saved(tmp), witness_file(tmp, detail="other failure")])
            with self.assertRaises(InputError):
                load_runs([witness_file(tmp)])
            first, second = saved(tmp, "a.json"), saved(tmp, "b.json")
            with self.assertRaises(InputError):
                load_runs([first, second, witness_file(tmp)])
            with self.assertRaises(InputError):
                load_runs([first, witness_file(tmp), witness_file(tmp, "again.json")])

    def test_rejects_documents_that_are_not_saved_results(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "witness.json"
            path.write_text(json.dumps({"version": 1, "case": "queue"}), encoding="utf-8")
            with self.assertRaises(InputError):
                load_run(path)


if __name__ == "__main__":
    unittest.main()
