"""Trusted synthetic coverage for advisory output and exit semantics."""

from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
from contextlib import redirect_stderr, redirect_stdout
import unittest

from refutal.advisory import RunMode, completed_exit
from refutal.evidence import Finding
from refutal.cli import main
from refutal.runner import Violation
from refutal.report import summarize_findings


def finding(outcome: str, **overrides) -> Finding:
    example = Finding(
        check="capacity-check",
        target="example/queue",
        outcome=outcome,
        duration_ms=0.0,
        tool_versions={"trace": "1"},
        scope="observed_trace",
        observed_steps=3,
        counterexample=Violation(2, "capacity", "size exceeds the configured range")
        if outcome == "counterexample" else None,
        reason=None,
    )
    return replace(example, **overrides)


class AdvisoryExitTests(unittest.TestCase):
    def test_advice_does_not_change_error_precedence(self):
        for mode in RunMode:
            with self.subTest(mode=mode):
                rows = [finding("counterexample"), finding("error", reason="input could not be read")]
                self.assertEqual(completed_exit(rows, mode), 2)

    def test_strict_mode_only_is_nonzero_for_a_reported_counterexample(self):
        rows = [finding("skipped"), finding("proved"), finding("counterexample")]
        self.assertEqual(completed_exit(rows, RunMode.STRICT), 1)
        self.assertEqual(completed_exit(rows, RunMode.NORMAL), 0)
        self.assertEqual(completed_exit(rows, RunMode.ADVISORY), 0)
        self.assertEqual(completed_exit(rows[:2], RunMode.STRICT), 0)

    def test_warning_keeps_observed_violation_and_counts(self):
        rows = [finding("counterexample"), finding("proved"), finding("skipped", reason="not enabled")]
        plain = summarize_findings(rows)
        advisory = summarize_findings(rows, advisory=True)
        self.assertNotIn("WARNING", plain)
        self.assertIn("WARNING COUNTEREXAMPLE", advisory)
        self.assertIn("step 2, 'capacity': size exceeds the configured range", advisory)
        self.assertIn("all 3 observed steps satisfied the configured checks", advisory)
        self.assertIn("1 proved, 1 counterexample, 0 error, 1 skipped", advisory)

    def test_opt_in_cli_reports_failure_without_changing_machine_outcome(self):
        args = ["run", "--check", "queue-counterexample"]
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(args + ["--warn-only", "--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["results"][0]["outcome"], "counterexample")
        self.assertIn("WARNING COUNTEREXAMPLE", err.getvalue())

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(args), 0)
            self.assertEqual(main(args + ["--strict"]), 1)

    def test_advisory_rejects_native_opt_ins_before_loading_config(self):
        for option in ("--allow-cbmc", "--allow-kani", "--allow-tlc"):
            with self.subTest(option=option):
                err = io.StringIO()
                with redirect_stderr(err):
                    code = main(["run", "--warn-only", option, "--config", "not-read.toml"])
                self.assertEqual(code, 2)
                self.assertIn("native checker opt-ins are not allowed", err.getvalue())
                self.assertNotIn("not-read", err.getvalue())

    def test_actions_warnings_are_opt_in_and_json_stdout_stays_valid(self):
        args = ["run", "--check", "queue-counterexample", "--json"]
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(main(args + ["--github-annotations"]), 2)
        self.assertIn("requires --warn-only", err.getvalue())

        for report_args, expected_prefix in (
            (["--warn-only"], "WARNING "),
            (["--warn-only", "--github-annotations"], "::warning title=Refutal advisory::"),
        ):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(args + report_args), 0)
            self.assertEqual(json.loads(out.getvalue())["results"][0]["outcome"], "counterexample")
            self.assertTrue(err.getvalue().startswith(expected_prefix), err.getvalue())

    def test_explicit_step_summary_contains_passing_and_failing_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            summary = Path(temp) / "summary.md"
            summary.write_text("earlier", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["run", "--github-summary", str(summary)]), 2)
            self.assertEqual(summary.read_text(encoding="utf-8"), "earlier")
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["run", "--warn-only", "--github-summary", str(summary)]), 0)
            content = summary.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("earlier\n\n### Refutal advisory"))
            self.assertIn("queue-safe", content)
            self.assertIn("queue-counterexample", content)
            self.assertIn("1 proved, 1 counterexample", content)
            self.assertNotIn("::warning", err.getvalue())

    def test_malformed_input_and_output_errors_are_not_green_under_advice(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            bad = folder / "bad.toml"
            bad.write_text("not a valid config", encoding="utf-8")
            summary = folder / "summary.md"
            summary.write_text("", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["run", "--warn-only", "--config", str(bad), "--github-summary", str(summary)]), 2)
            self.assertEqual(summary.read_bytes(), b"")
            self.assertIn("input error", err.getvalue())

            config_path = Path("refutal.toml").resolve()
            before = config_path.read_bytes()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["run", "--warn-only", "--config", str(config_path), "--github-summary", str(config_path)]), 2)
            self.assertEqual(config_path.read_bytes(), before)
            self.assertIn("aliases", err.getvalue())

            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["run", "--warn-only", "--github-summary", str(folder / "missing")]), 2)
            self.assertFalse((folder / "missing").exists())

    def test_completed_operational_error_remains_nonzero_with_full_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            for name in ("safe", "violation"):
                trace = f"{name}-trace.json"
                (p / trace).write_bytes((Path("examples/queue") / trace).read_bytes())
            config = p / "checks.toml"
            config.write_text(
                'version = 1\n[[targets]]\nname = "demo"\nrepo = "example/queue"\n'
                + "".join(
                    f'[[checks]]\nname = "{name}"\ntarget = "demo"\nadapter = "trace"\ntrace = "{trace}"\n'
                    '[[checks.rules]]\nname = "capacity"\nrule = "integer_range"\n'
                    'field = "size"\nminimum = 0\nmaximum = 3\n'
                    for name, trace in (
                        ("safe", "safe-trace.json"), ("violation", "violation-trace.json"), ("unreadable", "missing.json")
                    )
                )
                + '[[checks]]\nname = "optional"\ntarget = "demo"\nadapter = "fuzz"\nskip = "not enabled"\n',
                encoding="utf-8",
            )
            summary = p / "summary.md"
            summary.touch()
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main([
                    "run", "--config", str(config), "--warn-only", "--json",
                    "--github-annotations", "--github-summary", str(summary),
                ])
            self.assertEqual(code, 2)
            data = json.loads(out.getvalue())
            self.assertEqual([x["outcome"] for x in data["results"]], ["proved", "counterexample", "error", "skipped"])
            self.assertEqual(err.getvalue().count("::warning title=Refutal advisory::"), 1)
            self.assertIn("1 proved, 1 counterexample, 1 error, 1 skipped", summary.read_text(encoding="utf-8"))

    def test_completed_advisory_result_survives_an_optional_output_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "results.json"
            output.write_text("do not overwrite", encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main([
                    "run", "--warn-only", "--check", "queue-counterexample",
                    "--json", "--output", str(output),
                ])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(out.getvalue())["results"][0]["outcome"], "counterexample")
            self.assertIn("WARNING COUNTEREXAMPLE", err.getvalue())
            self.assertIn("Refutal input error", err.getvalue())
            self.assertEqual(output.read_text(encoding="utf-8"), "do not overwrite")

    def test_overfull_job_summary_fails_without_mutating_report_or_summary(self):
        from refutal.summary_file import MAX_STEP_SUMMARY_BYTES

        with tempfile.TemporaryDirectory() as temp:
            summary = Path(temp) / "summary.md"
            content = b"x" * MAX_STEP_SUMMARY_BYTES
            summary.write_bytes(content)
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main([
                    "run", "--warn-only", "--check", "queue-counterexample",
                    "--json", "--github-annotations", "--github-summary", str(summary),
                ])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(out.getvalue())["results"][0]["outcome"], "counterexample")
            self.assertEqual(err.getvalue().count("::warning title=Refutal advisory::"), 1)
            self.assertIn("1 MiB", err.getvalue())
            self.assertEqual(summary.read_bytes(), content)
