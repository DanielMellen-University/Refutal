from pathlib import Path
import unittest

from refutal.dashboard_model import SavedRun, SavedWitness
from refutal.explanation import Explanation, Step
from refutal.dashboard_pages import check_page, explain_command, index_page, replay_page, run_page
from refutal.evidence import Finding
from refutal.runner import Violation


def run(name="results.json"):
    return SavedRun(Path(name), (
        Finding("bounded", "example/demo", "counterexample", 1.5, {}, "observed_trace", 2,
                Violation(1, "capacity", "too big"), None),
        Finding("steady", "example/demo", "proved", 0.5, {}, "observed_trace", 3, None, None),
    ))


class DashboardPageTests(unittest.TestCase):
    def test_index_lists_runs_with_outcome_counts(self):
        document = index_page((run(), run("second.json")))
        self.assertIn('<a href="/run/0">results.json</a>', document)
        self.assertIn('<a href="/run/1">second.json</a>', document)
        self.assertIn("1 proved, 1 counterexample, 0 error, 0 skipped", document)


    def test_run_page_groups_checks_by_target(self):
        document = run_page(0, run())
        self.assertIn("<h2>example/demo</h2>", document)
        self.assertIn('<a href="/run/0/check/0">bounded</a>', document)
        self.assertIn("COUNTEREXAMPLE", document)
        self.assertIn('<a href="/run/0/check/1">steady</a>', document)

    def test_tables_name_their_columns_for_screen_readers(self):
        self.assertIn('<th scope="col">Run</th>', index_page((run(),)))
        self.assertIn('<th scope="col">Check</th>', run_page(0, run()))
        self.assertIn('<th scope="col">Observed steps</th>', run_page(0, run()))

    def test_run_page_filters_by_outcome(self):
        document = run_page(0, run(), outcome="proved")
        self.assertIn("steady", document)
        self.assertNotIn(">bounded</a>", document)


    def test_check_page_shows_counterexample_step_by_step(self):
        document = check_page(0, run(), 0)
        self.assertIn("Counterexample at step 1", document)
        self.assertIn("<code>capacity</code>", document)
        self.assertIn("too big", document)
        self.assertIn("failed at recorded step 1", document)
        self.assertIn('<a href="/run/0">Back to results.json</a>', document)

    def test_check_page_shows_proved_scope(self):
        document = check_page(0, run(), 1)
        self.assertIn("PROVED", document)
        self.assertIn("pass within the reported scope", document)


    def test_check_page_offers_replay_and_explain_command(self):
        document = check_page(0, run(), 0)
        self.assertIn('<a class="button" href="/run/0/check/0/replay">'
                      "Replay counterexample</a>", document)
        self.assertNotIn("<button", document)
        self.assertIn("Replay counterexample", document)
        self.assertIn("refutal explain results.json --check bounded --stdout-only", document)
        self.assertEqual(explain_command(run(), run().findings[1]),
                         "refutal explain results.json --check steady --stdout-only")

    def test_replay_page_replays_saved_counterexample(self):
        document = replay_page(0, run(), 0)
        self.assertIn("Recorded failure at step 1 of 2", document)
        self.assertIn("failed at recorded step 1", document)
        self.assertIn("No saved witness is associated", document)
        self.assertIn("refutal serve results.json witness.json", document)

    def test_pages_show_associated_witness_steps_and_replay_command(self):
        base = run()
        witness = SavedWitness(0, Path("queue-witness.json"), Explanation(
            "Observed trace: bounded",
            (Step("The trace recorded state 0 with 1 field."),
             Step("The trace recorded state 1 with 1 field."),
             Step("The check capacity failed at recorded step 1."))))
        with_witness = SavedRun(base.source, base.findings, (witness,))
        for document in (check_page(0, with_witness, 0), replay_page(0, with_witness, 0)):
            self.assertIn("Saved witness steps: queue-witness.json", document)
            self.assertIn("The trace recorded state 1 with 1 field.", document)
            self.assertIn("No checker or target was executed.", document)
        self.assertIn("refutal replay queue-witness.json", replay_page(0, with_witness, 0))

    def test_replay_page_without_counterexample(self):
        self.assertIn("no counterexample to replay", replay_page(0, run(), 1))


    def test_run_page_links_outcome_filters(self):
        document = run_page(0, run(), outcome="counterexample")
        self.assertIn('<a href="/run/0">all</a>', document)
        self.assertIn('<a href="/run/0?outcome=proved">proved</a>', document)
        self.assertIn("Showing counterexample checks only.", document)


    def test_empty_dashboard_states(self):
        self.assertIn("No saved runs loaded.", index_page(()))
        empty = SavedRun(Path("empty.json"), ())
        self.assertIn("No checks match.", run_page(0, empty))
        self.assertIn("No checks match.", run_page(0, run(), outcome="error"))


    def test_duplicate_checks_link_to_their_own_positions(self):
        row = run().findings[1]
        document = run_page(0, SavedRun(Path("dup.json"), (row, row)))
        self.assertIn('href="/run/0/check/0"', document)
        self.assertIn('href="/run/0/check/1"', document)


if __name__ == "__main__":
    unittest.main()
