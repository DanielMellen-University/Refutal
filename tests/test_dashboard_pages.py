from pathlib import Path
import unittest

from refutal.dashboard_model import SavedRun
from refutal.dashboard_pages import index_page, run_page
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

    def test_run_page_filters_by_outcome(self):
        document = run_page(0, run(), outcome="proved")
        self.assertIn("steady", document)
        self.assertNotIn(">bounded</a>", document)


if __name__ == "__main__":
    unittest.main()
