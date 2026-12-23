import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_cbmc_witness import captured
from test_cli import invoke


class CbmcCliTests(unittest.TestCase):
    def test_replay_and_explain_use_saved_c_evidence_without_invocation(self):
        result, record = captured()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "witness.json"
            path.write_text(json.dumps(record), encoding="utf-8")
            replayed = invoke("replay", path, "--json")
            explained = invoke("explain", path)
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            self.assertEqual(json.loads(replayed.stdout)["results"], [result.result.as_dict()])
            self.assertEqual(explained.returncode, 0, explained.stderr)
            self.assertIn("harness.c:7", explained.stdout)
            self.assertIn("step 2", explained.stdout)
