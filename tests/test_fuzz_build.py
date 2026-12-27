import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_build import build_harness, prepare_environment
from refutal.fuzz_exec import run_attempt
from refutal.fuzz_model import parse_fuzz_model
from refutal.fuzz_tools import select_tools
from refutal.jsonio import InputError

C_TARGET = b'''#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    if (argc != 2) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 2;
    int c, n = 0;
    while ((c = fgetc(f)) != EOF) if (c == 'Q') n++;
    fclose(f);
    if (n >= 2) abort();
    return 0;
}
'''


class FuzzBuildTests(unittest.TestCase):
    def test_python_harness_needs_no_build(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            model = parse_fuzz_model({"source": "h.py", "sha256": "d" * 64, "language": "python"})
            tools = select_tools(model, job, os.environ)
            built = build_harness(job, model, b"print(1)\n", tools, prepare_environment(job, job, os.environ))
            self.assertEqual(built.program[1], "harness.py")
            self.assertIsNone(built.build_command)
            self.assertEqual((job / "harness.py").read_bytes(), b"print(1)\n")

    def test_environment_is_private_and_offline(self):
        with TemporaryDirectory() as tmp:
            env = prepare_environment(Path(tmp), Path(tmp), {**os.environ, "SECRET_TOKEN": "x"})
        self.assertNotIn("SECRET_TOKEN", env)
        self.assertEqual(env["CARGO_NET_OFFLINE"], "true")

    def test_c_builtin_target_builds_and_aborts_on_marker(self):
        model = parse_fuzz_model({"source": "h.c", "sha256": "d" * 64, "language": "c", "engine": "builtin"})
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            tools = select_tools(model, job, os.environ)
            if tools.missing:
                self.skipTest(tools.missing)
            env = prepare_environment(job, job, os.environ)
            built = build_harness(job, model, C_TARGET, tools, env)
            (job / "bad").write_bytes(b"QQ")
            (job / "good").write_bytes(b"Q")
            self.assertTrue(run_attempt((*built.program, "bad"), job, env).crashed)
            self.assertFalse(run_attempt((*built.program, "good"), job, env).crashed)

    def test_broken_source_reports_build_failure(self):
        model = parse_fuzz_model({"source": "h.c", "sha256": "d" * 64, "language": "c", "engine": "builtin"})
        with TemporaryDirectory() as tmp:
            job = Path(tmp)
            tools = select_tools(model, job, os.environ)
            if tools.missing or shutil.which("gcc") is None and shutil.which("clang") is None and os.name != "nt":
                self.skipTest("no C compiler")
            with self.assertRaises(InputError):
                build_harness(job, model, b"this is not C", tools, prepare_environment(job, job, os.environ))
