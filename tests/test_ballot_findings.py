"""Offline, target-specific checks collected by the existing unittest job."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "findings" / "ballot.md"
PIN = "a38b43119fd2a3dd5c066066296dba7a1b5174af"


class BallotFindingsTests(unittest.TestCase):
    def test_report_pins_the_read_only_target(self):
        text = REPORT.read_text(encoding="utf-8")
        self.assertIn(f"https://github.com/DanielMellen-University/Ballot/tree/{PIN}", text)
        self.assertIn("read-only inspection", text)

    def test_report_does_not_turn_tool_absence_into_success(self):
        text = REPORT.read_text(encoding="utf-8")
        self.assertIn("Native verdict: not run.", text)
        self.assertIn("No property is reported as", text)
