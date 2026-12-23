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
            results = run_manifest(path)
        self.assertEqual([item.status for item in results], ["error", "fail"])
        self.assertIn("missing.json", results[0].reason)
        self.assertEqual(results[1].violation.step, 1)
