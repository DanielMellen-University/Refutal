"""Command-line entry point for local verification."""

import argparse
from pathlib import Path
import sys

from .jsonio import InputError
from .report import render_json, render_text
from .suite import run_manifest


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="refutal", description="Check invariants on observed traces.")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="run cases from a local manifest")
    check.add_argument("manifest", type=Path)
    check.add_argument("--json", action="store_true", help="emit a machine-readable report")
    check.add_argument("--strict", action="store_true", help="exit 1 on a reported invariant violation")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        run = run_manifest(args.manifest)
    except InputError as exc:
        print(f"Refutal input error: {ascii(str(exc))}", file=sys.stderr)
        return 2
    print((render_json if args.json else render_text)(run.results))
    if any(result.status == "error" for result in run.results):
        return 2
    if args.strict and any(result.status == "fail" for result in run.results):
        return 1
    return 0
