import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OVERVIEW = ROOT / "findings" / "README.md"

def overview():
    return OVERVIEW.read_text(encoding="utf-8")

def report(name):
    return (ROOT / "findings" / name).read_text(encoding="utf-8")

class FindingsOverviewTests(unittest.TestCase):
    def test_overview_exists_and_scopes_five_targets(self):
        text = overview()
        self.assertIn("# Refutal findings overview (RF-016)", text)
        for name in ["Relic", "Bedrock", "Silicon", "Ballot", "MONOLITH"]:
            self.assertIn(name, text)
        self.assertIn("read-only at a pinned commit", text)
