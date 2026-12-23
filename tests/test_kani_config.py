import unittest

from refutal.config import parse_config
from refutal.jsonio import InputError


def kani_config(repo="DanielMellen-University/Bedrock"):
    return {"version": 1, "targets": [{"name": "fixture", "repo": repo}], "checks": [{
        "name": "bounded-rust", "target": "fixture", "adapter": "kani",
        "kani": {"source": "fixture.rs", "sha256": "a" * 64, "unwind": 3},
    }]}


class KaniConfigTests(unittest.TestCase):
    def test_accepts_a_declarative_model_for_each_rust_target(self):
        for repo in ("Bedrock", "Ballot", "Silicon"):
            check, = parse_config(kani_config("DanielMellen-University/" + repo))
            self.assertEqual(check.kani.options.unwind, 3)
            self.assertIsNone(check.cbmc)

    def test_does_not_turn_other_targets_or_planned_entries_into_actions(self):
        with self.assertRaisesRegex(InputError, "Rust target"):
            parse_config(kani_config("DanielMellen-University/Wiretap"))
        cfg = kani_config()
        cfg["checks"][0].pop("kani")
        check, = parse_config(cfg)
        self.assertIsNone(check.kani)

    def test_run_cfg_is_read_only_by_default_and_round_trips_bounded_kani_findings(self):
        import json
        from pathlib import Path
        from unittest.mock import patch

        from refutal.evidence import findings_json, read_findings, run_config
        from refutal.kani_run import KaniRecord
        from refutal.report import explain_finding
        from refutal.runner import Result

        check, = parse_config(kani_config())
        record = KaniRecord(Result("bounded-rust::check", "pass", reason="Kani verified at unwind 3"),
                            1.0, program="0.69.0")
        with patch("refutal.evidence.run_kani", return_value=(record,)) as native:
            blocked, _ = run_config(Path("refutal.toml"), (check,))
            self.assertIn("--allow-kani", blocked[0].reason)
            native.assert_not_called()
            findings, _ = run_config(Path("refutal.toml"), (check,), allow_kani=True)
            native.assert_called_once()
        self.assertEqual(findings[0].outcome, "proved")
        self.assertEqual(findings[0].scope, "bounded_kani")
        self.assertIn("unwind 3", explain_finding(findings[0]))
        self.assertEqual(read_findings(json.loads(findings_json(findings))), findings)
        with self.assertRaisesRegex(InputError, "select fewer"):
            run_config(Path("refutal.toml"), (check, check, check), allow_kani=True)
