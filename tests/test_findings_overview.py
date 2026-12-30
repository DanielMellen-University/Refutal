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
    def test_summary_states_no_proof_no_bug_not_run(self):
        text = overview()
        self.assertIn("formally proved nothing", text)
        self.assertIn("found no bug and no counterexample", text)
        self.assertIn("a skip is not a pass", text)
        self.assertIn("No target is claimed proved or bug-free", text)
    def test_relic_row_matches_report(self):
        text = overview()
        self.assertIn("| [Relic](relic.md) | RF-011 |", text)
        self.assertIn("Not run:", text)
        self.assertIn("2c82070d294022c2e77a7d35751849166bd7e568", report("relic.md"))
    def test_bedrock_row_matches_report(self):
        text = overview()
        self.assertIn("| [Bedrock](bedrock.md) | RF-012 |", text)
        self.assertIn("Not run:", text)
        self.assertIn("68ad13f013b13287445feeca0f646e5458863cee", report("bedrock.md"))
    def test_silicon_row_matches_report(self):
        text = overview()
        self.assertIn("| [Silicon](silicon.md) | RF-013 |", text)
        self.assertIn("Not run:", text)
        self.assertIn("8a086280e902f0850cf5536b324b686189d775d4", report("silicon.md"))
    def test_ballot_row_matches_report(self):
        text = overview()
        self.assertIn("| [Ballot](ballot.md) | RF-014 |", text)
        self.assertIn("Not run:", text)
        self.assertIn("a38b43119fd2a3dd5c066066296dba7a1b5174af", report("ballot.md"))
    def test_monolith_row_matches_report(self):
        text = overview()
        self.assertIn("| [MONOLITH](monolith.md) | RF-015 |", text)
        self.assertIn("Not run:", text)
        self.assertIn("afddc59b96678ae274fe080b8b59c3ef0e975a36", report("monolith.md"))
    def test_result_vocabulary_defined(self):
        text = overview()
        for phrase in ["Proved within bounds", "Counterexample found", "Not run",
                       "Corroboration", "not a formal result"]:
            self.assertIn(phrase, text)
    def test_missing_tools_match_reports(self):
        text = overview()
        self.assertIn("CBMC is not installed", text)
        self.assertIn("Cargo and rustc absent", text)
        self.assertIn("Kani and Cargo not installed", text)
        self.assertIn("REFUTAL_TLC_JAR", text)
        self.assertIn("SHA-256 pin configured", text)
        self.assertIn("CBMC is not installed", report("relic.md"))
    def test_relic_bedrock_corroboration_numbers(self):
        text = overview()
        for num in ["GCC 13.3.0", "Python 3.12.16", "61 files", "965,491"]:
            self.assertIn(num, text)
        self.assertIn("965,491", report("bedrock.md"))
        self.assertIn("GCC 13.3.0", report("relic.md"))
    def test_silicon_ballot_corroboration_numbers(self):
        text = overview()
        for num in ["8 allocation masks", "512 retirement", "20 selection",
                    "1,180 states", "2,330", "3,534", "783,305", "2,868,555"]:
            self.assertIn(num, text)
        self.assertIn("783,305", report("ballot.md"))
        self.assertIn("512 retirement", report("silicon.md"))
    def test_monolith_corroboration_numbers(self):
        text = overview()
        for num in ["3 reachable states", "55 states", "366 operation",
                    "405 guard", "23 assertions", "GCC 14.2.0"]:
            self.assertIn(num, text)
        self.assertIn("405", report("monolith.md"))
    def test_no_real_bugs_listed(self):
        text = overview()
        self.assertIn("## Real bugs found", text)
        self.assertIn("None. No target report establishes an implementation bug", text)
        self.assertIn("No bug in", report("relic.md"))
    def test_limits_section_bounds_claims(self):
        text = overview()
        self.assertIn("would prove the bounded standalone model", text)
        self.assertIn("Targets were read-only", text)
        self.assertIn("not the target", text)
    def test_config_links_exist(self):
        text = overview()
        for slug in ["relic", "bedrock", "silicon", "ballot", "monolith"]:
            self.assertIn(f"specs/{slug}/refutal.toml", text)
            self.assertTrue((ROOT / "findings" / "specs" / slug / "refutal.toml").exists())
    def test_readme_links_overview(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("[findings/README.md](findings/README.md)", readme)
        self.assertIn("claims no proof and no target bug", readme)
    def test_relic_report_links_back_to_overview(self):
        self.assertIn("[findings overview](README.md)", report("relic.md"))
    def test_bedrock_report_links_back_to_overview(self):
        self.assertIn("[findings overview](README.md)", report("bedrock.md"))
    def test_silicon_report_links_back_to_overview(self):
        self.assertIn("[findings overview](README.md)", report("silicon.md"))
    def test_ballot_report_links_back_to_overview(self):
        self.assertIn("[findings overview](README.md)", report("ballot.md"))
    def test_monolith_report_links_back_to_overview(self):
        self.assertIn("[findings overview](README.md)", report("monolith.md"))
    def test_backlog_marks_rf016_done(self):
        backlog = (ROOT / "BACKLOG.md").read_text(encoding="utf-8")
        self.assertIn("**RF-016**", backlog)
        self.assertIn("(done, #18)", backlog)
    def test_monolith_c_fixture_not_claimed_in_ci(self):
        text = overview()
        self.assertIn("Python mirrors in CI", text)
        self.assertIn("standalone C fixture passed 23 assertions separately", text)
        self.assertIn("not in CI", text)
        self.assertNotIn("mirrors and C fixture in CI", text)
    def test_monolith_non_minimized_survivor_explicit(self):
        self.assertIn("topmost non-minimized survivor handoff", overview())
    def test_silicon_live_current_precondition_explicit(self):
        text = overview()
        self.assertIn("live-current precondition: current slot must be live", text)
        self.assertIn("live-current precondition", report("silicon.md"))
    def test_rf016_marker_sole_and_ordered_last(self):
        backlog = (ROOT / "BACKLOG.md").read_text(encoding="utf-8")
        self.assertEqual(backlog.count("(done, #18)"), 1)
        self.assertLess(backlog.index("**RF-015**"), backlog.index("**RF-016**"))
