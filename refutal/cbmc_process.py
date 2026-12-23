"""Run a preinstalled CBMC on only the verified private model copy."""

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Mapping

from .cbmc_model import CbmcModel
from .cbmc_source import read_pinned_source
from .repo_process import ProcessResult, build_environment, execute, external_search_path, job_base
from .repo_tools import ToolSpec, resolve_tool

CBMC = ToolSpec("cbmc", "install CBMC 6.x from https://github.com/diffblue/cbmc/releases and put it on PATH")


def find_cbmc(root: Path, search: str) -> Path | None:
    tool = resolve_tool(CBMC, external_search_path(search, root))
    if tool is None:
        return None
    try:
        return None if tool.resolve(strict=True).is_relative_to(root) else tool
    except (OSError, RuntimeError):
        return None


def invoke_cbmc(config: Path, model: CbmcModel, tool: Path, inherited: Mapping[str, str]) -> ProcessResult:
    data = read_pinned_source(config, model)
    root = config.absolute().parent.resolve(strict=True)
    with TemporaryDirectory(prefix="refutal-cbmc-", dir=job_base(root, inherited)) as directory:
        job = Path(directory).resolve()
        (job / "model.c").write_bytes(data)
        search = external_search_path(inherited.get("PATH", ""), root)
        env = build_environment(job, search, inherited)
        return execute((str(tool), *model.options.argv()), job, env, model.options.timeout)
