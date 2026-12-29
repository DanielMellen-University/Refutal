"""Validate the Bedrock findings inputs without a target clone or proof tool."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from refutal.cli import main
from refutal.config import read_config
from refutal.kani_discovery import discover_harnesses
from refutal.kani_source import read_kani_source

ROOT = Path(__file__).resolve().parents[1]
FINDINGS = ROOT / "findings"
SPEC = FINDINGS / "specs" / "bedrock"
PIN = "68ad13f013b13287445feeca0f646e5458863cee"


class BedrockInputsTests(unittest.TestCase):
    def test_source_provenance_is_pinned(self):
        target = json.loads((SPEC / "target.json").read_text(encoding="utf-8"))
        self.assertEqual(target["repo"], "DanielMellen-University/Bedrock")
        self.assertEqual(target["commit"], PIN)
        self.assertEqual(target["tree"], "c443714ac293b25b43779ed950c41d8b62489116")
        self.assertEqual(
            set(target["sources"]),
            {
                "README.md", "docs/CONCURRENCY.md", "docs/STORAGE.md", "src/mvcc.rs",
                "src/recovery.rs", "src/wal.rs", "tests/mvcc.rs", "tests/recovery.rs",
            },
        )
        for source, blob in target["sources"].items():
            with self.subTest(source=source):
                self.assertRegex(blob, r"^[0-9a-f]{40}$")

    def test_wal_source_uses_discoverable_top_level_proofs(self):
        source = (SPEC / "wal.rs").read_text(encoding="utf-8")
        self.assertIn("redo_committed_image", discover_harnesses(source))
        self.assertIn("undo_noncommitted_image", discover_harnesses(source))
        self.assertIn("undo_does_not_erase_a_later_commit", discover_harnesses(source))
        self.assertIn("undo_restores_multiple_writes_in_reverse", discover_harnesses(source))
        self.assertIn("repeat_recovery_keeps_the_committed_page", discover_harnesses(source))
        self.assertIn("a_commit_on_another_page_does_not_suppress_undo", discover_harnesses(source))
        self.assertIn("newest_committed_image_wins_redo", discover_harnesses(source))

    def test_mvcc_source_uses_discoverable_top_level_proofs(self):
        source = (SPEC / "mvcc.rs").read_text(encoding="utf-8")
        self.assertIn("older_snapshot_selects_first_newer_version", discover_harnesses(source))
        self.assertIn("pending_image_hides_an_uncommitted_overwrite", discover_harnesses(source))
        self.assertIn("collection_preserves_every_active_snapshot_read", discover_harnesses(source))
        self.assertIn("unrelated_commits_leave_the_page_snapshot_unchanged", discover_harnesses(source))

    def test_config_loads_the_exact_wal_bytes_with_a_bounded_unwind(self):
        config = SPEC / "refutal.toml"
        wal = next(check for check in read_config(config) if check.case.name == "bedrock-wal")
        self.assertEqual(wal.target, "DanielMellen-University/Bedrock")
        self.assertEqual(wal.case.adapter, "kani")
        self.assertEqual(wal.kani.options.unwind, 8)
        self.assertEqual(wal.kani.options.timeout, 90)
        self.assertEqual(read_kani_source(config, wal.kani).encode(), (SPEC / "wal.rs").read_bytes())

    def test_config_loads_the_exact_mvcc_bytes_as_a_distinct_check(self):
        config = SPEC / "refutal.toml"
        wal, mvcc = read_config(config)
        self.assertEqual((wal.case.name, mvcc.case.name), ("bedrock-wal", "bedrock-mvcc"))
        self.assertEqual(mvcc.target, wal.target)
        self.assertEqual(mvcc.case.adapter, "kani")
        self.assertEqual(mvcc.kani.options, wal.kani.options)
        self.assertNotEqual(mvcc.kani.sha256, wal.kani.sha256)
        self.assertEqual(read_kani_source(config, mvcc.kani).encode(), (SPEC / "mvcc.rs").read_bytes())

    def test_cli_lists_only_the_two_reviewed_kani_checks(self):
        out = StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["list", "--config", str(SPEC / "refutal.toml"), "--json"]), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["version"], 1)
        self.assertEqual(
            [(row["check"], row["adapter"]) for row in payload["checks"]],
            [("bedrock-wal", "kani"), ("bedrock-mvcc", "kani")],
        )

    def test_cli_never_runs_native_proofs_without_explicit_opt_in(self):
        args = ["run", "--config", str(SPEC / "refutal.toml"), "--strict", "--json"]
        out = StringIO()
        with patch("refutal.kani_run.invoke_kani") as invoke, redirect_stdout(out):
            self.assertEqual(main(args), 0)
            invoke.assert_not_called()
        results = json.loads(out.getvalue())["results"]
        self.assertEqual(len(results), 2)
        for row in results:
            self.assertEqual((row["scope"], row["outcome"]), ("not_run", "skipped"))
            self.assertIn("--allow-kani", row["reason"])

    def test_missing_solver_is_not_a_model_pass_after_opt_in(self):
        args = ["run", "--config", str(SPEC / "refutal.toml"), "--allow-kani", "--strict", "--json"]
        out = StringIO()
        with (
            patch("refutal.kani_run.find_kani", return_value=None),
            patch("refutal.kani_run.invoke_kani") as invoke,
            redirect_stdout(out),
        ):
            self.assertEqual(main(args), 0)
            invoke.assert_not_called()
        results = json.loads(out.getvalue())["results"]
        self.assertEqual([row["check"] for row in results], ["bedrock-wal", "bedrock-mvcc"])
        for row in results:
            self.assertEqual((row["scope"], row["outcome"]), ("not_run", "skipped"))
            self.assertIn("missing preinstalled Linux Kani", row["reason"])

    def test_recorded_evidence_shows_no_proof_or_native_execution(self):
        evidence = json.loads((SPEC / "run-evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(evidence["target_commit"], PIN)
        for row in evidence["kani"]["results"]:
            self.assertEqual((row["scope"], row["outcome"], row["observed_steps"]), ("not_run", "skipped", 0))
            self.assertIsNone(row["counterexample"])
            self.assertNotIn("kani", row["tool_versions"])
        native = evidence["native_check"]
        self.assertEqual(native["outcome"], "skipped")
        self.assertEqual((native["stages"], native["artifacts"]), ([], []))
        self.assertEqual(native["source"], evidence["native_plan"]["source"])

    def test_findings_cite_the_pinned_sources_and_exclude_sql_crash_safety(self):
        report = (FINDINGS / "bedrock.md").read_text(encoding="utf-8")
        for path in ("src/recovery.rs", "src/wal.rs", "src/mvcc.rs", "README.md"):
            self.assertIn(f"/Bedrock/blob/{PIN}/{path}", report)
        self.assertIn("No SQL crash-safety claim is made.", report)
        self.assertEqual(report.count("**Not run:**"), 2)

    def test_reproduction_lists_fixed_checked_entrypoints(self):
        report = (FINDINGS / "bedrock.md").read_text(encoding="utf-8")
        evidence = json.loads((SPEC / "run-evidence.json").read_text(encoding="utf-8"))
        self.assertIn("--approve-sha256 " + evidence["native_check"]["source"]["sha256"], report)
        self.assertIn("--allow-kani --strict --json", report)
        self.assertNotIn("--allow-fuzz", report)
        for recipe in ("build", "run"):
            command, = evidence["native_plan"][recipe]
            self.assertEqual(command[0], "cargo")
            self.assertEqual(command[-2:], ["--locked", "--offline"])
