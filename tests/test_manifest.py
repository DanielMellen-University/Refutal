from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.jsonio import InputError
from refutal.manifest import parse_manifest, parse_trace_path, resolve_trace


CHECK = {"name": "required", "field": "size", "rule": "present"}


def case(**overrides):
    return {"name": "queue", "adapter": "trace", "trace": "inputs/queue.json", "checks": [CHECK], **overrides}


class ManifestTests(unittest.TestCase):
    def test_schema_tracks_declared_order(self):
        cases = parse_manifest({"version": 1, "cases": [case(), case(name="b")]})
        self.assertEqual([item.name for item in cases], ["queue", "b"])
        self.assertEqual(cases[0].checks[0].name, "required")

    def test_schema_rejects_unsafe_or_ambiguous_inputs(self):
        for raw in (
            {"version": True, "cases": [case()]},
            {"version": 2, "cases": [case()]},
            {"version": 1, "cases": []},
            {"version": 1, "cases": [case(), case()]},
            {"version": 1, "cases": [case(checks=[CHECK, CHECK])]},
            {"version": 1, "cases": [case(command="run me")]},
            {"version": 1, "cases": [case(adapter="typo")]},
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(InputError):
                    parse_manifest(raw)

    def test_portable_relative_paths_only(self):
        for raw in ("../x", "/tmp/x", ".", "./t.json", "foo//bar.json", "C:/data", "foo\\bar", "x\x00"):
            with self.subTest(raw=raw):
                with self.assertRaises(InputError):
                    parse_trace_path(raw)

    def test_symlink_does_not_escape_manifest_directory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            suite = root / "suite"
            suite.mkdir()
            outside = root / "outside.json"
            outside.write_text("[]", encoding="utf-8")
            try:
                (suite / "trace.json").symlink_to(outside)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable")
            with self.assertRaisesRegex(InputError, "resolves outside"):
                resolve_trace(suite / "manifest.json", "trace.json")
