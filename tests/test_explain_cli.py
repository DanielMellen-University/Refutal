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

    def test_all_checker_kinds_have_numbered_cli_snapshots_from_fixture_data(self):
        common = {"version": 1, "case": "queue"}
        failure = {"step": 0, "invariant": "capacity", "detail": "hidden"}
        fixtures = {
            "cbmc": (
                {"trace": [{"stepType": "failure", "property": "capacity",
                            "sourceLocation": {"file": "fixtures/queue.c", "line": 4}}]},
                "CBMC: queue\n1. The check capacity failed at recorded step 0. (queue.c:4)\n",
            ),
            "kani": (
                {"model": {"source": "fixtures/queue.rs"},
                 "failure": {"identifier": "capacity", "line": 4, "trace_available": False}},
                "Kani: queue\n1. The witness contains no recorded trace.\n"
                "2. The check capacity failed at recorded step 0. (queue.rs:4)\n",
            ),
            "fuzz": (
                {"input_b64": "opaque fixture bytes", "violation": {**failure, "invariant": "crash"}},
                "Fuzz checker: queue\n"
                "1. The saved result records a failing input; its contents and replay details are omitted.\n"
                "2. It does not record the intervening state changes or establish the cause.\n"
                "3. The check crash failed at recorded step 0.\n",
            ),
            "tlc": (
                {"states": [{"index": 0, "changed": {"count": "1"}}], "classification": "invariant"},
                "TLC: queue\n1. TLC recorded the initial state with 1 variable.\n"
                "2. The check capacity failed at recorded step 0.\n",
            ),
        }
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for kind, (data, expected) in fixtures.items():
                with self.subTest(kind=kind):
                    path = root / f"{kind}.json"
                    path.write_text(json.dumps({**common, "kind": kind, "violation": failure, **data}), encoding="utf-8")
                    result = invoke(path)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout, expected.encode("utf-8"))
                    self.assertEqual(path.with_name(path.name + ".explanation.txt").read_bytes(), result.stdout)
