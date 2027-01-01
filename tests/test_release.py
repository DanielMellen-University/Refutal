import subprocess
import sys
import unittest
from pathlib import Path

import refutal

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_version_flag_reports_package_version(self):
        result = subprocess.run(
            [sys.executable, "-m", "refutal", "--version"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"refutal {refutal.__version__}")


if __name__ == "__main__":
    unittest.main()
