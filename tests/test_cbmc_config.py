import unittest

from refutal.config import parse_config
from refutal.jsonio import InputError


class CbmcConfigTests(unittest.TestCase):
    def config(self, repo="DanielMellen-University/Wiretap", adapter="cbmc"):
        return {
            "version": 1,
            "targets": [{"name": "model", "repo": repo}],
            "checks": [{"name": "bounded", "target": "model", "adapter": adapter, "cbmc": {
                "source": "fixture.c", "sha256": "a" * 64, "unwind": 5,
            }}],
        }

    def test_config_records_resolved_model_settings_without_running(self):
        record, = parse_config(self.config())
        self.assertEqual(record.case.adapter, "cbmc")
        self.assertEqual(record.cbmc.options.unwind, 5)
        self.assertEqual(record.cbmc.source, "fixture.c")

    def test_only_declared_c_repos_support_model_settings(self):
        for cfg in (self.config("example/foreign"), self.config(adapter="trace")):
            with self.assertRaisesRegex(InputError, "Relic or Wiretap C target"):
                parse_config(cfg)

    def test_planned_adapter_configuration_remains_readable(self):
        cfg = self.config()
        cfg["checks"][0].pop("cbmc")
        record, = parse_config(cfg)
        self.assertIsNone(record.cbmc)

    def test_cfg_run_remains_read_only_until_cbmc_is_opted_in(self):
        from pathlib import Path
        from unittest.mock import patch

        from refutal.evidence import findings_json, read_findings, run_config
        from refutal.runner import Result
        import json

        checks = parse_config(self.config())
        with patch("refutal.evidence.run_cbmc", return_value=(Result("bounded", "pass", reason="unwind 5"),
                                                              None, "CBMC 6.0.0", None)) as run:
            blocked, witness = run_config(Path("refutal.toml"), checks)
            self.assertEqual(blocked[0].outcome, "skipped")
            self.assertEqual(blocked[0].scope, "not_run")
            self.assertIn("--allow-cbmc", blocked[0].reason)
            self.assertIsNone(witness)
            run.assert_not_called()
            proved, witness = run_config(Path("refutal.toml"), checks, allow_cbmc=True)
            run.assert_called_once()
            self.assertIsNone(witness)
        self.assertEqual(proved[0].outcome, "proved")
        self.assertEqual(proved[0].scope, "bounded_cbmc")
        self.assertEqual(proved[0].tool_versions["cbmc"], "CBMC 6.0.0")
        self.assertEqual(read_findings(json.loads(findings_json(proved))), proved)

    def test_proof_report_describes_the_model_bound_not_trace_length(self):
        from refutal.evidence import Finding
        from refutal.report import explain_finding

        finding = Finding("bounded", "Wiretap", "proved", 0.0, {}, "bounded_cbmc", 0, None, "CBMC verified at unwind 6")
        explanation = explain_finding(finding)
        self.assertIn("unwind 6", explanation)
        self.assertNotIn("0 observed steps", explanation)
