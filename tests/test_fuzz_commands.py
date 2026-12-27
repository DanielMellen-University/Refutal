import os
from pathlib import Path
import unittest

from refutal.fuzz_commands import (
    afl_minimize, afl_run, builtin_build, cargo_fuzz_minimize, cargo_fuzz_project, cargo_fuzz_run,
    libfuzzer_build, libfuzzer_minimize, libfuzzer_replay, libfuzzer_run, replay_template,
)
from refutal.jsonio import InputError


class FuzzCommandTests(unittest.TestCase):
    def test_libfuzzer_commands_carry_seed_budget_and_length(self):
        binary = Path("/job/fuzz")
        self.assertEqual(libfuzzer_run(binary, 7, 5, 64, "artifacts", "corpus"), (
            str(binary), "-seed=7", "-max_total_time=5", "-max_len=64", "-artifact_prefix=artifacts/",
            "-print_final_stats=1", "corpus",
        ))
        self.assertIn("-minimize_crash=1", libfuzzer_minimize(binary, "artifacts/crash-1", "artifacts/min", 5))
        self.assertIn("-exact_artifact_path=artifacts/min", libfuzzer_minimize(binary, "artifacts/crash-1", "artifacts/min", 5))
        self.assertEqual(libfuzzer_replay(binary, "in.bin")[-2:], ("-runs=1", "in.bin"))
        self.assertIn("-fsanitize=fuzzer,address", libfuzzer_build(Path("/usr/bin/clang"), "h.c", "fuzz"))

    def test_builtin_build_commands_per_compiler(self):
        self.assertEqual(builtin_build(Path("/usr/bin/rustc"), "rust", "h.rs", "t")[1:3], ("--edition", "2021"))
        gcc = builtin_build(Path("/usr/bin/gcc"), "c", "h.c", "t")
        self.assertEqual(gcc[-3:], ("-o", "t", "h.c"))
        if os.name == "nt":
            self.assertIn("/Fe:t.exe", builtin_build(Path("C:/cl.exe"), "c", "h.c", "t.exe"))

    def test_afl_commands_use_seed_and_time_limit(self):
        run = afl_run(Path("/usr/bin/afl-fuzz"), Path("/job/t"), 3, 8, "in", "out")
        self.assertEqual(run[run.index("-s") + 1], "3")
        self.assertEqual(run[run.index("-V") + 1], "8")
        self.assertEqual(run[-2:], (str(Path("/job/t")), "@@"))
        self.assertEqual(afl_minimize(Path("/usr/bin/afl-tmin"), Path("/job/t"), "c", "m")[1:5], ("-i", "c", "-o", "m"))

    def test_cargo_fuzz_commands_and_project_layout(self):
        run = cargo_fuzz_run(Path("/usr/bin/cargo-fuzz"), 9, 4, 32)
        self.assertIn("-seed=9", run)
        self.assertIn("-max_total_time=4", run)
        self.assertIn("--offline", run)
        self.assertEqual(cargo_fuzz_minimize(Path("cf"), "fuzz/artifacts/harness/crash-x")[1:3], ("tmin", "--offline"))
        files = cargo_fuzz_project(b"#![no_main]\n")
        self.assertEqual(files["fuzz/fuzz_targets/harness.rs"], b"#![no_main]\n")
        self.assertIn(b"cargo-fuzz = true", files["fuzz/Cargo.toml"])

    def test_replay_templates_are_portable(self):
        self.assertEqual(replay_template("libfuzzer"), ("{binary}", "-runs=1", "{input}"))
        self.assertEqual(replay_template("builtin"), ("{binary}", "{input}"))
        self.assertEqual(replay_template("afl"), ("{binary}", "{input}"))
        with self.assertRaises(InputError):
            replay_template("other")
