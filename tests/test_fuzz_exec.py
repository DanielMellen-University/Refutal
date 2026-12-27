import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_exec import Attempt, run_attempt


class FuzzExecTests(unittest.TestCase):
    def test_exit_codes_and_input_file_arguments(self):
        with TemporaryDirectory() as tmp:
            script = Path(tmp) / "h.py"
            script.write_text("import sys\ndata = open(sys.argv[1], 'rb').read()\nsys.exit(3 if b'X' in data else 0)\n")
            (Path(tmp) / "bad").write_bytes(b"aXb")
            (Path(tmp) / "good").write_bytes(b"abc")
            bad = run_attempt((sys.executable, str(script), "bad"), Path(tmp), os.environ)
            good = run_attempt((sys.executable, str(script), "good"), Path(tmp), os.environ)
        self.assertTrue(bad.crashed)
        self.assertEqual(bad.failure_kind(), "exit code 3")
        self.assertFalse(good.crashed)

    def test_timeout_is_not_a_crash(self):
        attempt = run_attempt((sys.executable, "-c", "import time; time.sleep(5)"), Path.cwd(), os.environ, timeout=0.3)
        self.assertTrue(attempt.timed_out)
        self.assertFalse(attempt.crashed)

    def test_missing_or_relative_program_is_an_error(self):
        self.assertIsNotNone(run_attempt(("python",), Path.cwd(), os.environ).start_error)
        self.assertIsNotNone(run_attempt((str(Path.cwd() / "does-not-exist-rf005"),), Path.cwd(), os.environ).start_error)

    @unittest.skipIf(os.name == "nt", "POSIX signals")
    def test_signal_death_is_named(self):
        attempt = run_attempt((sys.executable, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGABRT)"), Path.cwd(), os.environ)
        self.assertTrue(attempt.crashed)
        self.assertEqual(attempt.failure_kind(), "signal SIGABRT")

    def test_sanitizer_output_is_classified(self):
        self.assertEqual(Attempt(1, False, "==1==ERROR: AddressSanitizer: heap-buffer-overflow").failure_kind(), "sanitizer error")
