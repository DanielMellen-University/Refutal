"""Opt-in CLI for read-only repository adapters."""

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path

from .repo_run import check_target, inspect_target
from .repo_targets import get_target, targets


def add_repo_arguments(parser: argparse.ArgumentParser) -> None:
    commands = parser.add_subparsers(dest="repository_command", required=True)
    listing = commands.add_parser("list", help="list built-in repository adapters")
    listing.add_argument("--json", action="store_true")
    plan = commands.add_parser("plan", help="inspect a selected local project without running code")
    check = commands.add_parser("check", help="build and test a reviewed, explicitly pinned local source copy")
    for command in (plan, check):
        command.add_argument("target", help="one of the targets listed by repo list")
        command.add_argument("--workspace", required=True, type=Path, help="the explicitly selected local directory")
        command.add_argument("--path", default=".", help="project path relative to the workspace")
        command.add_argument("--json", action="store_true")
    check.add_argument("--approve-sha256", help="reviewed source pin printed by repo plan; no pin means no code runs")
    check.add_argument("--timeout", type=int, default=120, help="seconds per command (1 to 600)")


def repository_command(args: argparse.Namespace) -> int:
    if args.repository_command == "list":
        entries = [{"target": x.key, "repo": x.repo, "language": x.recipe.language} for x in targets()]
        if args.json:
            print(json.dumps({"version": 1, "targets": entries}, sort_keys=True))
        else:
            print("\n".join(f"{item['target']}: {item['language']} ({item['repo']})" for item in entries))
        return 0

    target = get_target(args.target)
    if args.repository_command == "plan":
        plan = inspect_target(target, args.workspace, args.path, os.environ.get("PATH", ""))
        if args.json:
            print(json.dumps({"version": 1, **asdict(plan)}, sort_keys=True))
        else:
            print(f"{plan.repo} ({plan.language})")
            print(f"Source SHA-256: {plan.source.sha256} ({plan.source.files} files, {plan.source.bytes} bytes)")
            print("Build: " + "; ".join(" ".join(x) for x in plan.build))
            print("Run: " + "; ".join(" ".join(x) for x in plan.run))
            for message in plan.missing:
                print(message)
        return 0

    result = check_target(target, args.workspace, args.path, args.approve_sha256, os.environ, args.timeout)
    if args.json:
        print(json.dumps({"version": 1, **asdict(result)}, sort_keys=True))
    else:
        print(f"{result.target}: {result.outcome}")
        if result.reason is not None:
            print(result.reason)
        for step in result.stages:
            print(f"  {step.stage} #{step.step}: {step.tool}, status {step.exit_code}")
            if step.diagnostic:
                print(f"    {step.diagnostic}")
        if result.artifacts:
            print(f"Collected {len(result.artifacts)} declared artifacts; use --json to see them.")
    return {"passed": 0, "skipped": 0, "failed": 1, "error": 2}[result.outcome]
