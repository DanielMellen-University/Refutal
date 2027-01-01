"""Command-line entry point for local verification."""

import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import sys
from typing import BinaryIO

from . import __version__
from .advisory import RunMode, completed_exit
from .config import ConfiguredCheck, read_config
from .dashboard_model import load_runs
from .dashboard_server import make_server
from .evidence import findings_json, read_findings, run_config
from .explain_file import open_evidence
from .explain_result import explain_result, explanation_payload
from .github_advisory import annotations, protect_log_text, render_summary
from .jsonio import InputError, MAX_DOCUMENT_BYTES, decode_json, load_json
from .kani_witness import replay_kani
from .repo_cli import add_repo_arguments, repository_command
from .report import advisory_warning, render_json, render_text, summarize_findings
from .suite import run_manifest
from .summary_file import append_summary, open_summary
from .witness import replay


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="refutal", description="Check invariants on observed traces.")
    parser.add_argument("--version", action="version", version=f"refutal {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="run cases from a local manifest")
    check.add_argument("manifest", type=Path)
    check.add_argument("--json", action="store_true", help="emit a machine-readable report")
    check.add_argument("--witness", type=Path, help="write the first failing case witness to a new file")
    check.add_argument("--strict", action="store_true", help="exit 1 on a reported invariant violation")
    witness = commands.add_parser("replay", help="reproduce a recorded witness without source files")
    witness.add_argument("witness", type=Path)
    witness.add_argument("--json", action="store_true", help="emit a machine-readable report")
    witness.add_argument("--rust-test", type=Path, help="write a generated Kani replay test to a new file")
    run = commands.add_parser("run", help="run checks from refutal.toml")
    run.add_argument("--config", type=Path, default=Path("refutal.toml"))
    run.add_argument("--check", action="append", help="run a named check; repeat to select several")
    run.add_argument("--json", action="store_true", help="emit versioned results on stdout")
    run.add_argument("--output", type=Path, help="write results to a new JSON file")
    run.add_argument("--witness", type=Path, help="write the first failing case witness to a new file")
    policy = run.add_mutually_exclusive_group()
    policy.add_argument("--strict", action="store_true", help="exit 1 for a counterexample")
    policy.add_argument(
        "--warn-only", action="store_true",
        help="warn on observed counterexamples; input and operational errors still fail",
    )
    run.add_argument("--github-annotations", action="store_true", help="emit escaped Actions warnings in advisory mode")
    run.add_argument(
        "--github-summary", type=Path,
        help="append an advisory report to the absolute GitHub step-summary file",
    )
    run.add_argument("--allow-cbmc", action="store_true", help="run the installed checker on reviewed pinned C models")
    run.add_argument("--allow-kani", action="store_true", help="run preinstalled Kani on reviewed pinned Rust models")
    run.add_argument("--allow-tlc", action="store_true", help="run preinstalled TLC on reviewed pinned TLA+ models")
    run.add_argument("--allow-fuzz", action="store_true", help="fuzz reviewed pinned harnesses with a fixed seed and time budget")

    listing = commands.add_parser("list", help="list configured checks without running them")
    listing.add_argument("--config", type=Path, default=Path("refutal.toml"))
    listing.add_argument("--json", action="store_true")

    explain = commands.add_parser("explain", help="explain saved evidence without replay or checker execution")
    explain.add_argument("file", type=Path)
    explain.add_argument("--check", help="explain only the named check from saved evidence")
    explain.add_argument("--stdout-only", action="store_true", help="print without creating a sibling file")

    report = commands.add_parser("report", help="summarize saved JSON results by target")
    report.add_argument("file", type=Path)
    serve = commands.add_parser("serve", help="serve a local dashboard over saved JSON results",
                        description="Serve a local dashboard over saved JSON results, localhost only.")
    serve.add_argument("files", nargs="+", type=Path, help="saved results files to list as runs, plus optional saved witness files matched to their counterexamples")
    serve.add_argument("--host", default="127.0.0.1", help="numeric IPv4 loopback address to bind (default 127.0.0.1)")
    serve.add_argument("--port", type=int, default=8765, help="port to bind (default 8765)")
    add_repo_arguments(commands.add_parser("repo", help="plan or check explicitly selected local projects"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "repo":
            return repository_command(args)
        if args.command == "serve":
            return _serve_command(args)
        if args.command in ("run", "list", "explain", "report"):
            return _configured_command(args)
        render = render_json if args.json else render_text
        if args.command == "replay":
            raw = load_json(args.witness)
            if args.rust_test is not None:
                result, generated = replay_kani(raw)
                if generated is None:
                    raise InputError("Kani witness has no concrete test values to export")
                with args.rust_test.open("x", encoding="utf-8", newline="\n") as output:
                    output.write(generated)
            else:
                result = replay(raw)
            print(render([result]))
            return 0
        run = run_manifest(args.manifest, collect_witness=args.witness is not None)
        if args.witness is not None and run.witness is not None:
            _write_witness(args.witness, run.witness)
    except (InputError, OSError) as exc:
        message = f"Refutal input error: {ascii(str(exc))}"
        if getattr(args, "warn_only", False):
            message = protect_log_text(message)
        print(message, file=sys.stderr)
        return 2
    print(render(run.results))
    if any(result.status == "error" for result in run.results):
        return 2
    if args.strict and any(result.status == "fail" for result in run.results):
        return 1
    return 0


def _write_witness(path: Path, value: dict) -> None:
    try:
        payload = (json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
        decode_json(payload)
    except (ValueError, RecursionError) as exc:
        raise InputError(f"witness cannot be replayed: {exc}") from exc
    with path.open("xb") as target:
        target.write(payload)


def _configured_command(args: argparse.Namespace) -> int:
    if args.command in ("run", "list"):
        if args.command == "run" and not args.warn_only:
            if args.github_annotations:
                raise InputError("--github-annotations requires --warn-only")
            if args.github_summary is not None:
                raise InputError("--github-summary requires --warn-only")
        if args.command == "run" and args.warn_only and (args.allow_cbmc or args.allow_kani or args.allow_tlc or args.allow_fuzz):
            raise InputError("--warn-only is for observed data; native checker opt-ins are not allowed")
        checks = read_config(args.config)
        if args.command == "list":
            rows = [{"check": item.case.name, "target": item.target, "adapter": item.case.adapter} for item in checks]
            if args.json:
                print(json.dumps({"version": 1, "checks": rows}, sort_keys=True))
            else:
                for row in rows:
                    print(f"{ascii(row['check'])} : {ascii(row['target'])} ({ascii(row['adapter'])})")
            return 0

        destination = nullcontext()
        if args.github_summary is not None:
            protected = [args.config]
            protected.extend(path for path in (args.output, args.witness) if path is not None)
            protected.extend(args.config.parent / entry.case.trace for entry in checks if entry.case.trace is not None)
            destination = open_summary(args.github_summary, protected=protected)
        with destination as summary:
            return _run_configured(args, checks, summary)

    if args.command == "explain":
        with open_evidence(args.file) as source:
            payload = explanation_payload(explain_result(source.read(), check=args.check))
            if not args.stdout_only:
                source.save(payload)
        stream = getattr(sys.stdout, "buffer", None)
        if stream is None:
            sys.stdout.write(payload.decode("utf-8"))
        else:
            stream.write(payload)
        return 0

    print(summarize_findings(read_findings(load_json(args.file)), source=str(args.file)))
    return 0


def _run_configured(args: argparse.Namespace, checks: tuple[ConfiguredCheck, ...], summary: BinaryIO | None) -> int:
    findings, witness = run_config(
        args.config, checks, selected=args.check, collect_witness=args.witness is not None, allow_cbmc=args.allow_cbmc,
        allow_kani=args.allow_kani, allow_tlc=args.allow_tlc, allow_fuzz=args.allow_fuzz,
    )
    report = findings_json(findings)
    # A completed advisory report remains available if a subsequent
    # optional output or witness destination fails.
    if args.warn_only:
        _print_configured(args, report, findings)
    if args.output is not None:
        _write_new_json(args.output, report)
    if args.witness is not None and witness is not None:
        _write_witness(args.witness, witness)
    if not args.warn_only:
        _print_configured(args, report, findings)
    if summary is not None:
        append_summary(summary, render_summary(findings))
    mode = RunMode.ADVISORY if args.warn_only else RunMode.STRICT if args.strict else RunMode.NORMAL
    return completed_exit(findings, mode)



def _print_configured(args, report, findings) -> None:
    console = report if args.json else summarize_findings(findings, advisory=args.warn_only)
    print(protect_log_text(console, json_document=args.json) if args.warn_only else console)
    if args.github_annotations:
        for line in annotations(findings):
            print(line, file=sys.stderr)
    elif args.json and args.warn_only:
        for item in findings:
            if item.outcome == "counterexample":
                print(protect_log_text(advisory_warning(item)), file=sys.stderr)

def _write_new_json(path: Path, text: str) -> None:
    payload = (text + "\n").encode("utf-8")
    if len(payload) > MAX_DOCUMENT_BYTES:
        raise InputError("output is too large to read back")
    with path.open("xb") as output:
        output.write(payload)


def _serve_command(args: argparse.Namespace) -> int:
    """Serve saved runs on localhost until interrupted. No external calls."""
    runs = load_runs(args.files)
    server = make_server(runs, host=args.host, port=args.port)
    host, port = server.server_address[:2]
    print(f"Refutal dashboard at http://{host}:{port}/ (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
