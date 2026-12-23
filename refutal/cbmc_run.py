"""Execute an explicitly authorized CBMC check and retain portable evidence."""

from pathlib import Path
from typing import Mapping

from .cbmc_counterexample import cbmc_counterexample
from .cbmc_model import CbmcModel
from .cbmc_output import decode_cbmc_output
from .cbmc_process import CBMC, find_cbmc, invoke_cbmc
from .cbmc_verdict import classify_cbmc
from .cbmc_witness import build_cbmc_witness
from .jsonio import InputError
from .runner import Result


def run_cbmc(
    config: Path, name: str, model: CbmcModel, inherited: Mapping[str, str], *, collect_witness: bool,
) -> tuple[Result, dict | None, str | None, str | None]:
    try:
        root = config.absolute().parent.resolve(strict=True)
        tool = find_cbmc(root, inherited.get("PATH", ""))
        if tool is None:
            return Result(name, "skip", reason=CBMC.unavailable()), None, None, None
        process = invoke_cbmc(config, model, tool, inherited)
        if process.message is not None or process.exit_code is None:
            raise InputError(process.message or "CBMC process could not start")
        if process.exit_code not in (0, 5, 10):
            raise InputError(f"CBMC command exited with tool error {process.exit_code}")
        output = decode_cbmc_output(process.output, model.source)
        verdict = classify_cbmc(output, process.exit_code, model.options.unwind)
        if verdict.failed is None:
            return Result(name, verdict.status, reason=verdict.reason), None, output.program, verdict.scope_note
        found = cbmc_counterexample(name, model.source, verdict.failed, verdict.reason)
        witness = build_cbmc_witness(model, output.program, found) if collect_witness else None
        return found.result, witness, output.program, verdict.scope_note
    except (InputError, OSError) as exc:
        detail = str(exc) if isinstance(exc, InputError) else exc.strerror or type(exc).__name__
        return Result(name, "error", reason=detail), None, None, None
