import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.config import read_config
from refutal.evidence import Finding, findings_json, read_findings, run_config
from refutal.jsonio import InputError
from test_config import CONFIG


class EvidenceTests(unittest.TestCase):
    def test_format_separates_failed_observation_from_tool_error_or_skip(self):
        config = CONFIG + """
[[checks]]
name = "unavailable"
target = "demo"
adapter = "kani"

[[checks]]
name = "unreadable"
target = "demo"
adapter = "trace"
trace = "missing.json"

[[checks.rules]]
name = "required"
rule = "present"
field = "size"
"""
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "refutal.toml"
            path.write_text(config, encoding="utf-8")
            trace = path.with_name("trace.json")
            trace.write_text('[{"size": 4}]', encoding="utf-8")
            checks = read_config(path)
            findings, witness = run_config(path, checks, collect_witness=True)
            trace.write_text('[{"size": 3}]', encoding="utf-8")
            passed, _ = run_config(path, checks, selected=["bounded"])
            with self.assertRaisesRegex(InputError, "unknown configured checks"):
                run_config(path, checks, selected=["typo"])
        rows = json.loads(findings_json(findings))["results"]
        self.assertEqual([row["outcome"] for row in rows], ["counterexample", "skipped", "error"])
        self.assertEqual(rows[0]["target"], "example/demo")
        self.assertEqual(rows[0]["check"], "bounded")
        self.assertEqual(rows[0]["scope"], "observed_trace")
        self.assertGreaterEqual(rows[0]["duration_ms"], 0)
        self.assertIn("python", rows[0]["tool_versions"])
        self.assertNotIn("kani", rows[1]["tool_versions"])
        self.assertEqual(rows[0]["counterexample"]["step"], 0)
        self.assertEqual(witness["case"], "bounded")
        self.assertEqual([row.outcome for row in passed], ["proved"])

    def test_report_roundtrip_and_invalid_records(self):
        finding = Finding("bounded", "example/demo", "proved", 0, {"trace": "1"}, "observed_trace", 1, None, None)
        encoded = findings_json([finding])
        self.assertEqual(read_findings(json.loads(encoded)), [finding])
        for override in (
            {"outcome": "counterexample"},
            {"target": []},
            {"duration_ms": -1},
            {"tool_versions": {"trace": 1}},
        ):
            raw = json.loads(encoded)
            raw["results"][0].update(override)
            with self.assertRaises(InputError):
                read_findings(raw)
