"""Fixed argument vectors for building harnesses and running fuzzers."""

import os
from pathlib import Path

from .jsonio import InputError

EXE = ".exe" if os.name == "nt" else ""
LIBFUZZER_CRASH_EXIT = 77


def binary_name(stem: str) -> str:
    return stem + EXE


def builtin_build(compiler: Path, language: str, source: str, output: str) -> tuple[str, ...]:
    tool = str(compiler)
    if compiler.stem.lower() == "cl":
        flags = ("/nologo", "/EHsc") if language == "cpp" else ("/nologo",)
        return (tool, *flags, source, f"/Fe:{output}")
    if language == "rust":
        return (tool, "--edition", "2021", "-o", output, source)
    return (tool, "-O1", "-g", "-o", output, source)


def libfuzzer_build(compiler: Path, source: str, output: str) -> tuple[str, ...]:
    return (str(compiler), "-g", "-O1", "-fsanitize=fuzzer,address", "-o", output, source)


def libfuzzer_run(binary: Path, seed: int, time_budget: int, max_len: int, artifacts: str, corpus: str) -> tuple[str, ...]:
    return (
        str(binary), f"-seed={seed}", f"-max_total_time={time_budget}", f"-max_len={max_len}",
        f"-artifact_prefix={artifacts}/", "-print_final_stats=1", corpus,
    )


def libfuzzer_minimize(binary: Path, crash: str, output: str, time_budget: int) -> tuple[str, ...]:
    return (
        str(binary), "-minimize_crash=1", f"-max_total_time={max(time_budget, 10)}",
        f"-exact_artifact_path={output}", crash,
    )


def libfuzzer_replay(binary: Path, input_path: str) -> tuple[str, ...]:
    return (str(binary), "-runs=1", input_path)


def builtin_replay(program: tuple[str, ...], input_path: str) -> tuple[str, ...]:
    return (*program, input_path)


def afl_build(compiler: Path, source: str, output: str) -> tuple[str, ...]:
    return (str(compiler), "-g", "-o", output, source)


def afl_run(fuzzer: Path, binary: Path, seed: int, time_budget: int, inputs: str, output: str) -> tuple[str, ...]:
    return (
        str(fuzzer), "-i", inputs, "-o", output, "-s", str(seed), "-V", str(time_budget),
        "-m", "none", "--", str(binary), "@@",
    )


def afl_minimize(minimizer: Path, binary: Path, crash: str, output: str) -> tuple[str, ...]:
    return (str(minimizer), "-i", crash, "-o", output, "-m", "none", "--", str(binary), "@@")


def cargo_fuzz_project(source: bytes) -> dict[str, bytes]:
    """Lay out a cargo-fuzz project around one reviewed harness file."""
    return {
        "Cargo.toml": b'[package]\nname = "refutal-harness"\nversion = "0.0.0"\nedition = "2021"\n\n[dependencies]\n',
        "src/lib.rs": b"",
        "fuzz/Cargo.toml": (
            b'[package]\nname = "refutal-harness-fuzz"\nversion = "0.0.0"\nedition = "2021"\npublish = false\n\n'
            b'[package.metadata]\ncargo-fuzz = true\n\n[dependencies]\nlibfuzzer-sys = "0.4"\n\n'
            b'[dependencies.refutal-harness]\npath = ".."\n\n[[bin]]\nname = "harness"\n'
            b'path = "fuzz_targets/harness.rs"\ntest = false\ndoc = false\nbench = false\n'
        ),
        "fuzz/fuzz_targets/harness.rs": source,
    }


def cargo_fuzz_run(cargo_fuzz: Path, seed: int, time_budget: int, max_len: int) -> tuple[str, ...]:
    return (
        str(cargo_fuzz), "run", "--offline", "harness", "--", f"-seed={seed}",
        f"-max_total_time={time_budget}", f"-max_len={max_len}", "-artifact_prefix=artifacts/",
    )


def cargo_fuzz_minimize(cargo_fuzz: Path, crash: str) -> tuple[str, ...]:
    return (str(cargo_fuzz), "tmin", "--offline", "harness", crash)


def cargo_fuzz_replay(cargo_fuzz: Path, input_path: str) -> tuple[str, ...]:
    return (str(cargo_fuzz), "run", "--offline", "harness", input_path)


def replay_template(engine: str) -> tuple[str, ...]:
    if engine == "libfuzzer":
        return ("{binary}", "-runs=1", "{input}")
    if engine == "cargo-fuzz":
        return ("cargo-fuzz", "run", "--offline", "harness", "{input}")
    if engine in ("builtin", "afl"):
        return ("{binary}", "{input}")
    raise InputError(f"unknown fuzz engine {engine!r}")
