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
