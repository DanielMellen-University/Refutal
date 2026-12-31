import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from refutal.evidence import Finding, findings_json


def invoke(*args):
    return subprocess.run([sys.executable, "-m", "refutal", *map(str, args)],
                          capture_output=True, text=True, check=False, timeout=30)


def saved(root):
    path = Path(root) / "results.json"
    path.write_text(findings_json([
        Finding("steady", "example/demo", "proved", 0.5, {}, "observed_trace", 3, None, None),
    ]) + "\n", encoding="utf-8")
    return path


class DashboardCliTests(unittest.TestCase):
    def test_serve_help_names_local_dashboard(self):
        result = invoke("serve", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("local dashboard", result.stdout)
        self.assertIn("--port", result.stdout)

    def test_serve_refuses_non_loopback_host(self):
        with TemporaryDirectory() as tmp:
            result = invoke("serve", saved(tmp), "--host", "0.0.0.0", "--port", "0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("localhost only", result.stderr)

    def test_serve_rejects_missing_results_file(self):
        with TemporaryDirectory() as tmp:
            result = invoke("serve", Path(tmp) / "missing.json", "--port", "0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("input error", result.stderr)


if __name__ == "__main__":
    unittest.main()
