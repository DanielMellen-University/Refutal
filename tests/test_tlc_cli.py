from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.cli import main
from refutal.repo_process import ProcessResult
from refutal.tlc_install import InstalledTlc

from test_tlc_run import FAIL, PASS


def invoke(*args):
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(list(map(str, args)))
    return code, out.getvalue(), err.getvalue()


class TlcCliTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.config = self.root / "refutal.toml"
        spec, cfg = b"---- MODULE Toy ----\n====", b"SPECIFICATION Spec\n"
        (self.root / "Toy.tla").write_bytes(spec)
        (self.root / "Safe.cfg").write_bytes(cfg)
        self.config.write_text(f"""version = 1
[[targets]]
name = "toy"
repo = "local/toy"
[[checks]]
name = "tlc-example"
target = "toy"
adapter = "tla"
[checks.tla]
spec = "Toy.tla"
config = "Safe.cfg"
spec_sha256 = "{sha256(spec).hexdigest()}"
config_sha256 = "{sha256(cfg).hexdigest()}"
""", encoding="utf-8")
        self.installed = InstalledTlc(self.root / "unused", b"fixture", "f" * 64)

    def test_list_is_read_only_and_default_run_requires_opt_in(self):
        with patch("refutal.tlc_run.find_tlc") as find:
            code, out, error = invoke("list", "--config", self.config, "--json")
            self.assertEqual((code, error), (0, ""))
            self.assertEqual(json.loads(out)["checks"][0]["adapter"], "tla")
            code, out, error = invoke("run", "--config", self.config, "--json", "--strict")
        self.assertEqual((code, error), (0, ""))
        self.assertEqual(json.loads(out)["results"][0]["outcome"], "skipped")
        find.assert_not_called()

    def test_strict_failure_saves_data_only_trace_and_replays_after_inputs_removed(self):
        report, witness = self.root / "report.json", self.root / "witness.json"
        with (
            patch("refutal.tlc_run.find_tlc", return_value=self.installed),
            patch("refutal.tlc_run.invoke_tlc", return_value=ProcessResult((), 12, None, FAIL)),
        ):
            code, out, error = invoke("run", "--config", self.config, "--allow-tlc", "--strict",
                                      "--json", "--output", report, "--witness", witness)
        self.assertEqual((code, error), (1, ""))
        self.assertEqual(json.loads(out)["results"][0]["outcome"], "counterexample")
        self.assertEqual(json.loads(witness.read_text())["states"][1]["changed"], {"x": "1"})
        for name in ("Toy.tla", "Safe.cfg", "refutal.toml"):
            (self.root / name).unlink()
        with patch("refutal.tlc_run.find_tlc") as find:
            code, out, error = invoke("replay", witness, "--json")
            find.assert_not_called()
        self.assertEqual((code, error), (0, ""))
        self.assertEqual(json.loads(out)["results"][0]["violation"]["invariant"], "Safe")
        self.assertEqual(invoke("report", report)[0], 0)
        self.assertEqual(invoke("explain", witness)[0], 0)

    def test_proof_does_not_create_witness(self):
        witness = self.root / "witness.json"
        with (
            patch("refutal.tlc_run.find_tlc", return_value=self.installed),
            patch("refutal.tlc_run.invoke_tlc", return_value=ProcessResult((), 0, None, PASS)),
        ):
            code, out, error = invoke("run", "--config", self.config, "--allow-tlc", "--strict", "--json", "--witness", witness)
        self.assertEqual((code, error), (0, ""))
        self.assertEqual(json.loads(out)["results"][0]["outcome"], "proved")
        self.assertFalse(witness.exists())
