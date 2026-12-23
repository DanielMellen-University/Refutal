import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.cli import _write_witness
from refutal.jsonio import InputError

from test_config import CONFIG


def invoke(*args):
    return subprocess.run([sys.executable, "-m", "refutal", *map(str, args)], capture_output=True, text=True, check=False)


def failing_manifest(root):
    manifest = root / "manifest.json"
    (root / "state.json").write_text('[{"size": 1}, {"size": 4}]', encoding="utf-8")
    manifest.write_text(json.dumps({
        "version": 1,
        "cases": [{"name": "queue", "adapter": "trace", "trace": "state.json", "checks": [
            {"name": "capacity", "rule": "integer_range", "field": "size", "minimum": 0, "maximum": 3},
        ]}],
    }), encoding="utf-8")
    return manifest


class CliTests(unittest.TestCase):
    def test_default_warns_and_strict_mode_fails(self):
        with TemporaryDirectory() as tmp:
            path = failing_manifest(Path(tmp))
            nonblocking = invoke("check", path)
            strict = invoke("check", path, "--strict", "--json")
        self.assertEqual(nonblocking.returncode, 0, nonblocking.stderr)
        self.assertIn("FAIL 'queue': step 1", nonblocking.stdout)
        self.assertEqual(strict.returncode, 1, strict.stderr)
        self.assertEqual(json.loads(strict.stdout)["results"][0]["violation"]["invariant"], "capacity")

    def test_read_errors_are_nonzero_regardless_of_warning_mode(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = failing_manifest(root)
            (root / "state.json").unlink()
            result = invoke("check", manifest, "--json")
            manifest.unlink()
            missing = invoke("check", manifest)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["results"][0]["status"], "error")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("input error", missing.stderr)

    def test_replay_success_is_reproduced_failure_not_process_failure(self):
        raw = {
            "version": 1, "case": "queue",
            "checks": [{"name": "capacity", "rule": "integer_range", "field": "size", "minimum": 0, "maximum": 3}],
            "states": [{"size": 4}],
            "violation": {"step": 0, "invariant": "capacity", "detail": "expected integer 'size' in [0, 3], got 4"},
        }
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "witness.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            good = invoke("replay", path, "--json")
            raw["states"][0]["size"] = 2
            path.write_text(json.dumps(raw), encoding="utf-8")
            bad = invoke("replay", path)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertEqual(json.loads(good.stdout)["results"][0]["violation"]["step"], 0)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("does not reproduce", bad.stderr)

    def test_generated_witness_is_replayable_and_existing_file_is_not_overwritten(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = failing_manifest(root)
            witness = root / "counterexample.json"
            original = invoke("check", path, "--witness", witness, "--json")
            self.assertEqual(original.returncode, 0, original.stderr)
            captured = witness.read_bytes()
            second = invoke("check", path, "--witness", witness)
            self.assertEqual(second.returncode, 2)
            self.assertEqual(witness.read_bytes(), captured)
            path.unlink()
            (root / "state.json").unlink()
            repeated = invoke("replay", witness, "--json")
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(json.loads(original.stdout), json.loads(repeated.stdout))

    def test_configured_run_list_explain_and_report(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "refutal.toml"
            config.write_text(CONFIG, encoding="utf-8")
            trace = root / "trace.json"
            listing = invoke("list", "--config", config, "--json")
            self.assertEqual(listing.returncode, 0, listing.stderr)
            self.assertEqual(json.loads(listing.stdout)["checks"][0]["check"], "bounded")
            self.assertFalse(trace.exists())

            trace.write_text('[{"size": 3}, {"size": 4}]', encoding="utf-8")
            output = root / "result.json"
            witness = root / "counterexample.json"
            run = invoke("run", "--config", config, "--output", output, "--witness", witness, "--strict", "--json")
            self.assertEqual(run.returncode, 1, run.stderr)
            self.assertEqual(json.loads(run.stdout), json.loads(output.read_text(encoding="utf-8")))
            self.assertEqual(json.loads(run.stdout)["results"][0]["outcome"], "counterexample")
            trace.unlink()
            config.unlink()

            report = invoke("report", output)
            explanation = invoke("explain", output, "--check", "bounded")
            portable = invoke("explain", witness)
            missing = invoke("explain", output, "--check", "missing")
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertIn("example/demo", report.stdout)
        self.assertIn("COUNTEREXAMPLE", report.stdout)
        self.assertEqual(explanation.returncode, 0, explanation.stderr)
        self.assertIn("step 1", explanation.stdout)
        self.assertEqual(portable.returncode, 0, portable.stderr)
        self.assertIn("step 1", portable.stdout)
        self.assertEqual(missing.returncode, 2)

    def test_configured_witness_round_trips_the_json_integer_boundary(self):
        template = CONFIG.replace(
            'rule = "integer_range"\nminimum = 0\nmaximum = 3',
            'rule = "equals"\nexpected = [{ nested = [INTEGER] }]',
        )
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "refutal.toml"
            trace = root / "trace.json"
            witness = root / "witness.json"
            trace.write_text('[{"size":0}]', encoding="utf-8")
            config.write_text(template.replace("INTEGER", "-" + "9" * 100), encoding="utf-8")
            result = invoke("run", "--config", config, "--witness", witness, "--strict", "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout)["results"][0]["outcome"], "counterexample")
            trace.unlink()
            config.unlink()
            replayed = invoke("replay", witness, "--json")
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            self.assertEqual(json.loads(replayed.stdout)["results"][0]["violation"]["step"], 0)

            rejected = root / "rejected.json"
            trace.write_text('[{"size":0}]', encoding="utf-8")
            config.write_text(template.replace("INTEGER", "-" + "9" * 101), encoding="utf-8")
            result = invoke("run", "--config", config, "--witness", rejected, "--strict")
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertIn("integer exceeds 100 digits", result.stderr)
            self.assertFalse(rejected.exists())

    def test_witness_larger_than_replay_reader_limit_is_not_saved(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "witness.json"
            with patch("refutal.jsonio.MAX_DOCUMENT_BYTES", 16):
                with self.assertRaisesRegex(InputError, "document exceeds 16 bytes"):
                    _write_witness(path, {"states": [{"value": "large payload"}]})
            self.assertFalse(path.exists())
