from pathlib import Path
import unittest

from refutal.cbmc_source import read_pinned_source
from refutal.config import read_config

FIXTURES = Path(__file__).resolve().parents[1] / "examples" / "cbmc"
CONFIG = FIXTURES / "refutal.toml"


class CbmcFixtureTests(unittest.TestCase):
    def test_example_config_pins_two_standalone_model_sources(self):
        checks = read_config(CONFIG)
        self.assertEqual([check.case.name for check in checks], ["sample-pass", "sample-fail"])
        sources = [read_pinned_source(CONFIG, check.cbmc) for check in checks]
        self.assertIn(b"sample <= 3u", sources[0])
        self.assertIn(b"sample < 3u", sources[1])
        self.assertTrue(all(b'__CPROVER_input("sample", sample)' in source for source in sources))

    def test_native_cbmc_checks_only_synthetic_models_when_installed(self):
        import json
        import os
        from tempfile import TemporaryDirectory

        from refutal.cbmc_process import find_cbmc
        from test_cli import invoke

        if find_cbmc(FIXTURES, os.environ.get("PATH", "")) is None:
            self.skipTest("preinstalled CBMC 6.x unavailable; native model checks not run")
        with TemporaryDirectory() as directory:
            witness = Path(directory) / "counterexample.json"
            proved = invoke("run", "--config", CONFIG, "--check", "sample-pass", "--allow-cbmc", "--strict", "--json")
            self.assertEqual(proved.returncode, 0, proved.stdout + proved.stderr)
            result, = json.loads(proved.stdout)["results"]
            self.assertEqual(result["scope"], "bounded_cbmc")
            self.assertEqual(result["outcome"], "proved", result)
            failed = invoke("run", "--config", CONFIG, "--check", "sample-fail", "--allow-cbmc", "--strict", "--json",
                            "--witness", witness)
            self.assertEqual(failed.returncode, 1, failed.stdout + failed.stderr)
            result, = json.loads(failed.stdout)["results"]
            self.assertEqual(result["outcome"], "counterexample")
            self.assertIn("fail.c:11", result["counterexample"]["detail"])
            record = json.loads(witness.read_text(encoding="utf-8"))
            self.assertIn("sample", [item["id"] for item in record["inputs"]])
            replayed = invoke("replay", witness, "--json")
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            self.assertEqual(json.loads(replayed.stdout)["results"][0]["violation"], result["counterexample"])
