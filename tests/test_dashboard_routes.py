from pathlib import Path
import unittest

from refutal.dashboard_model import SavedRun
from refutal.dashboard_routes import route
from refutal.evidence import Finding
from refutal.runner import Violation


def runs():
    return (SavedRun(Path("results.json"), (
        Finding("bounded", "example/demo", "counterexample", 1.5, {}, "observed_trace", 2,
                Violation(1, "capacity", "too big"), None),
        Finding("steady", "example/demo", "proved", 0.5, {}, "observed_trace", 3, None, None),
    )),)


class DashboardRouteTests(unittest.TestCase):
    def test_routes_index_run_check_and_replay(self):
        self.assertIn("Saved runs", route(runs(), "/")[1])
        self.assertIn("example/demo", route(runs(), "/run/0")[1])
        self.assertIn("Counterexample at step 1", route(runs(), "/run/0/check/0")[1])
        self.assertIn("Replay: bounded", route(runs(), "/run/0/check/0/replay")[1])
        for target in ("/", "/run/0", "/run/0/check/1"):
            self.assertEqual(route(runs(), target)[0], 200)

    def test_outcome_filter_query(self):
        status, document = route(runs(), "/run/0?outcome=proved")
        self.assertEqual(status, 200)
        self.assertIn(">steady</a>", document)
        self.assertNotIn(">bounded</a>", document)
        self.assertEqual(route(runs(), "/run/0?outcome=passed")[0], 400)

    def test_malformed_targets_are_400(self):
        for target in ("http://127.0.0.1/run/0", "//evil.example/run/0",
                       "/run/0000000", "/run/0/check/0000000", "/run/0#frag",
                       "\\run\\0", "/" + "x" * 3000):
            self.assertEqual(route(runs(), target)[0], 400, target[:40])

    def test_unknown_pages_are_404(self):
        for target in ("/nope", "/run/9", "/run/0/check/9", "/run/x", "/run/0/check/0/nope",
                       "/run/\u00b2", "/run/0/check/1\u00b2", "/run/\u0661\u0662"):
            self.assertEqual(route(runs(), target)[0], 404, target)


if __name__ == "__main__":
    unittest.main()
