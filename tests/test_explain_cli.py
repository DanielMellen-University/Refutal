import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


def invoke(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-B", "-m", "refutal", "explain", *map(str, args)],
        capture_output=True, check=False, timeout=10,
    )


def write_witness(path: Path) -> bytes:
    payload = json.dumps({
        "version": 1, "case": "queue",
        "states": [{"size": 1}, {"size": 2}],
        "violation": {"step": 1, "invariant": "capacity", "detail": "not public"},
    }).encode()
    path.write_bytes(payload)
    return payload


class ExplainCliTests(unittest.TestCase):
    def test_explain_prints_and_saves_the_same_evidence_without_replay(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "witness.json"
            payload = write_witness(path)
            shown = invoke(path)
            self.assertEqual(shown.returncode, 0, shown.stderr)
            sibling = path.with_name("witness.json.explanation.txt")
            self.assertEqual(shown.stdout, sibling.read_bytes())
            self.assertIn(b"The check capacity failed at recorded step 1.", shown.stdout)
            self.assertNotIn(b"not public", shown.stdout)
            self.assertEqual(path.read_bytes(), payload)
            repeated = invoke(path, "--stdout-only")
            self.assertEqual(repeated.returncode, 0, repeated.stderr)
            self.assertEqual(repeated.stdout, shown.stdout)

    def test_filter_miss_creates_no_sidecar(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "witness.json"
            write_witness(path)
            result = invoke(path, "--check", "absent")
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(result.stdout, b"")
            self.assertEqual(list(path.parent.iterdir()), [path])
