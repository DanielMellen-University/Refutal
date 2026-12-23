"""Comparable repository check stages with read-only inspection by default."""

from dataclasses import dataclass
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Mapping

from .jsonio import InputError
from .repo_adapter import Command, Language
from .repo_artifacts import Artifact, collect
from .repo_locate import detect, locate
from .repo_paths import local_target
from .repo_process import ProcessResult, build_environment, execute, external_search_path, job_base
from .repo_snapshot import Pin, pin_tree
from .repo_targets import Target
from .repo_tools import resolve_tool


@dataclass(frozen=True)
class Plan:
    target: str
    repo: str
    language: Language
    markers: tuple[str, ...]
    source: Pin
    build: tuple[tuple[str, ...], ...]
    run: tuple[tuple[str, ...], ...]
    missing: tuple[str, ...]


def inspect_target(target: Target, workspace: Path, relative: str, path: str) -> Plan:
    source = local_target(workspace, relative)
    recipe = target.recipe
    language = detect(recipe, source)
    _, missing = preflight(target, source, path)
    return Plan(
        target.key, target.repo, language, locate(recipe, source), pin_tree(source),
        tuple(command.declared_argv() for command in recipe.build),
        tuple(command.declared_argv() for command in recipe.run),
        missing,
    )


def preflight(target: Target, source: Path, path: str) -> tuple[dict[str, Path], tuple[str, ...]]:
    search = external_search_path(path, source)
    paths, missing = {}, []
    for requirement in target.recipe.tools:
        exe = resolve_tool(requirement, search)
        try:
            safe = exe is not None and not exe.resolve(strict=True).is_relative_to(source)
        except (OSError, RuntimeError):
            safe = False
        if safe:
            paths[requirement.name] = exe
        else:
            missing.append(requirement.unavailable())
    return paths, tuple(missing)


@dataclass(frozen=True)
class Stage:
    stage: str
    step: int
    tool: str
    args: tuple[str, ...]
    exit_code: int | None
    diagnostic: str | None
    output: str


class LocalAdapter:
    """Stock language adapter; new checkers can provide the same stage methods."""

    def __init__(self, target: Target) -> None:
        self.target = target

    def detect(self, source: Path) -> Language:
        return detect(self.target.recipe, source)

    def locate(self, source: Path) -> tuple[str, ...]:
        return locate(self.target.recipe, source)

    def build(self, job: Path, tools: dict[str, Path], env: Mapping[str, str], timeout: float) -> tuple[Stage, ...]:
        return self._steps("build", self.target.recipe.build, job, tools, env, timeout)

    def run(self, job: Path, tools: dict[str, Path], env: Mapping[str, str], timeout: float) -> tuple[Stage, ...]:
        return self._steps("run", self.target.recipe.run, job, tools, env, timeout)

    def collect(self, job: Path) -> tuple[Artifact, ...]:
        return collect(job, self.target.recipe.artifacts)

    @staticmethod
    def _steps(
        stage: str, commands: tuple[Command, ...], job: Path,
        tools: dict[str, Path], env: Mapping[str, str], timeout: float,
    ) -> tuple[Stage, ...]:
        results = []
        for index, command in enumerate(commands, start=1):
            path = tools[command.tool.name]
            result: ProcessResult = execute((str(path), *command.args), job, env, timeout)
            # Keep the result shareable by not embedding the host tool path.
            results.append(Stage(stage, index, command.tool.name, command.args, result.exit_code, result.message,
                                 result.output))
            if result.exit_code != 0 or result.message is not None:
                break
        return tuple(results)


@dataclass(frozen=True)
class CheckResult:
    target: str
    outcome: str
    reason: str | None
    source: Pin | None
    stages: tuple[Stage, ...] = ()
    artifacts: tuple[Artifact, ...] = ()


def check_target(
    target: Target, workspace: Path, relative: str, approved: str | None,
    inherited: Mapping[str, str], timeout: float = 120,
) -> CheckResult:
    if not 0 < timeout <= 600:
        raise InputError("repository command timeout must be in (0, 600] seconds")
    if approved is None:
        return CheckResult(target.key, "skipped", "source approval required; inspect and pin the local source first", None)
    if re.fullmatch(r"[0-9a-f]{64}", approved) is None:
        raise InputError("approved source SHA-256 must be 64 lowercase hexadecimal digits")
    source = local_target(workspace, relative)
    adapter = LocalAdapter(target)
    adapter.detect(source)
    with TemporaryDirectory(prefix="refutal-repo-", dir=job_base(source, inherited)) as directory:
        job = Path(directory).resolve()
        copied = job / "src"
        copied.mkdir()
        pin = pin_tree(source, copied)
        if pin.sha256 != approved:
            return CheckResult(target.key, "error", "source changed or pin does not match; no commands started", pin)
        adapter.locate(copied)
        inherited_path = inherited.get("PATH", "")
        tools, missing = preflight(target, source, inherited_path)
        if missing:
            return CheckResult(target.key, "skipped", "; ".join(missing), pin)
        env = build_environment(job, external_search_path(inherited_path, source), inherited)
        build = adapter.build(job, tools, env, timeout)
        if build and (build[-1].exit_code != 0 or build[-1].diagnostic is not None):
            return CheckResult(target.key, "error", "repository build stage failed", pin, build, adapter.collect(job))
        run = adapter.run(job, tools, env, timeout)
        if run and (run[-1].diagnostic is not None or run[-1].exit_code is None):
            outcome, reason = "error", "repository check could not finish"
        elif run and run[-1].exit_code != 0:
            outcome, reason = "failed", "repository checks reported failure (not a model-checking counterexample)"
        else:
            outcome, reason = "passed", None
        return CheckResult(target.key, outcome, reason, pin, (*build, *run), adapter.collect(job))
