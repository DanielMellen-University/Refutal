from pathlib import Path
import http.client
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from refutal.evidence import Finding, findings_json
from refutal.runner import Violation


def invoke(*args):
    return subprocess.run([sys.executable, "-m", "refutal", *map(str, args)],
                          capture_output=True, text=True, check=False, timeout=30)


def saved(root):
    path = Path(root) / "results.json"
    path.write_text(findings_json([
        Finding("bounded", "example/demo", "counterexample", 1.5, {}, "observed_trace", 2,
                Violation(1, "capacity", "too big"), None),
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
        self.assertIn("numeric IPv4 loopback", result.stderr)

    def test_serve_rejects_missing_results_file(self):
        with TemporaryDirectory() as tmp:
            result = invoke("serve", Path(tmp) / "missing.json", "--port", "0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("input error", result.stderr)


    def test_serve_end_to_end_over_http(self):
        with TemporaryDirectory() as tmp:
            process = subprocess.Popen(
                [sys.executable, "-m", "refutal", "serve", str(saved(tmp)), "--port", "0"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                banner = process.stdout.readline()
                port = int(re.search(r"127\.0\.0\.1:(\d+)", banner).group(1))
                pages = {}
                for name, target in (("index", "/"), ("run", "/run/0"),
                                     ("check", "/run/0/check/0"),
                                     ("replay", "/run/0/check/0/replay")):
                    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                    connection.request("GET", target)
                    response = connection.getresponse()
                    pages[name] = (response.status, response.read().decode("utf-8"))
                    connection.close()
            finally:
                process.terminate()
                process.wait(timeout=10)
                process.stdout.close()
                process.stderr.close()
        self.assertIn("results.json", pages["index"][1])
        self.assertIn("example/demo", pages["run"][1])
        self.assertIn("Counterexample at step 1", pages["check"][1])
        self.assertIn("Replay counterexample", pages["check"][1])
        self.assertIn("Recorded failure at step 1", pages["replay"][1])
        self.assertTrue(all(status == 200 for status, _ in pages.values()))


if __name__ == "__main__":
    unittest.main()
