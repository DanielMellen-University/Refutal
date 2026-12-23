import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_cli import invoke
from test_kani_witness import sample_witness


class KaniCliTests(unittest.TestCase):
    def test_replay_writes_rust_test_once_and_explains_failure_without_rust(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            witness, generated = root / "witness.json", root / "replay.rs"
            witness.write_text(json.dumps(sample_witness()), encoding="utf-8")
            replay = invoke("replay", witness, "--json", "--rust-test", generated)
            self.assertEqual(replay.returncode, 0, replay.stdout + replay.stderr)
            self.assertEqual(json.loads(replay.stdout)["results"][0]["status"], "fail")
            code = generated.read_bytes()
            self.assertIn(b"kani::concrete_playback_run(concrete_vals, check_sample);", code)
            explained = invoke("explain", witness)
            self.assertIn("fixture.rs:8", explained.stdout)
            overwritten = invoke("replay", witness, "--rust-test", generated)
            self.assertEqual(overwritten.returncode, 2)
            self.assertEqual(generated.read_bytes(), code)

    def test_no_concrete_values_does_not_emit_a_fake_rust_test(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            witness, generated = root / "witness.json", root / "replay.rs"
            witness.write_text(json.dumps(sample_witness(None)), encoding="utf-8")
            self.assertEqual(invoke("replay", witness).returncode, 0)
            absent = invoke("replay", witness, "--rust-test", generated)
            self.assertEqual(absent.returncode, 2)
            self.assertIn("no concrete test values", absent.stderr)
            self.assertFalse(generated.exists())

    def test_mocked_solver_end_to_end_saves_named_failure_and_generates_rust_replay(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch

        from refutal.cli import main
        from refutal.kani_process import KaniCapture
        from refutal.repo_process import ProcessResult
        from test_kani_concrete import printed
        from test_kani_fixtures import CONFIG
        from test_kani_properties import failed_property, property_export
        from test_kani_verdict import SUCCESS

        def simulate(root, source, name, opts, installed, inherited):
            self.assertIn(name, source)
            if name == "sample_passes":
                return KaniCapture(ProcessResult((), 0, None, SUCCESS.replace("check_sample", name)),
                                   property_export(name, opts.unwind))
            return KaniCapture(ProcessResult((), 1, None, printed(name, vectors="    vec![3],")),
                               property_export(name, opts.unwind, failures=(failed_property(name),), concrete=True))

        with TemporaryDirectory() as temp:
            witness, generated = Path(temp) / "witness.json", Path(temp) / "replay.rs"
            args = ["run", "--config", str(CONFIG), "--allow-kani", "--strict", "--json", "--witness", str(witness)]
            with patch("refutal.kani_run.find_kani", return_value=None), patch("refutal.kani_run.invoke_kani") as runner:
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(args), 0)
                self.assertIn("missing preinstalled Linux Kani", json.loads(out.getvalue())["results"][0]["reason"])
                runner.assert_not_called()
                self.assertFalse(witness.exists())
            with patch("refutal.kani_run.find_kani", return_value=object()), patch(
                "refutal.kani_run.invoke_kani", side_effect=simulate,
            ) as runner:
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(args), 1)
                self.assertEqual(runner.call_count, 2)
            findings = json.loads(out.getvalue())["results"]
            self.assertEqual([(f["check"], f["outcome"]) for f in findings],
                             [("sample::sample_passes", "proved"), ("sample::sample_fails", "counterexample")])
            decoded = json.loads(witness.read_text(encoding="utf-8"))
            self.assertEqual(decoded["bytes"], [[3]])
            exported = invoke("replay", witness, "--rust-test", generated, "--json")
            self.assertEqual(exported.returncode, 0, exported.stdout + exported.stderr)
            self.assertEqual(json.loads(exported.stdout)["results"][0]["violation"], findings[1]["counterexample"])
