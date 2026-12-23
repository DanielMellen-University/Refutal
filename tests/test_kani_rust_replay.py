"""Compile only a generated test and trusted stub, not a checkout or real solver."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from refutal.kani_playback import render_playback

_STUB = """
mod kani {
    use std::cell::Cell;
    thread_local! { static INPUT: Cell<u8> = const { Cell::new(0) }; }
    pub fn any_byte() -> u8 { INPUT.with(|state| state.get()) }
    pub fn concrete_playback_run(values: Vec<Vec<u8>>, proof: fn()) {
        assert_eq!(values, vec![vec![3u8]]);
        INPUT.with(|state| state.set(values[0][0]));
        proof();
    }
}
fn check_sample() {
    assert!(kani::any_byte() < 3, "synthetic replay recovered the failing input");
}
"""


class KaniGeneratedRustTests(unittest.TestCase):
    def test_rendered_rust_compiles_and_replays_a_real_failure_with_a_trusted_stub(self):
        rustc = shutil.which("rustc")
        if rustc is None:
            if os.environ.get("REFUTAL_REQUIRE_NATIVE_FIXTURES") == "1":
                self.fail("rustc is required for the generated-Rust replay fixture")
            self.skipTest("rustc unavailable; generated Rust not compiled locally")
        with TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            source, output = home / "replay.rs", home / ("replay.exe" if os.name == "nt" else "replay")
            source.write_text(_STUB + render_playback("check_sample", ((3,),)), encoding="utf-8")
            build = subprocess.run((rustc, "--edition=2021", "--test", str(source), "-o", str(output)),
                                   cwd=home, text=True, capture_output=True, timeout=75, check=False)
            self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
            actual = subprocess.run((str(output),), cwd=home, text=True, capture_output=True, timeout=12, check=False)
            self.assertNotEqual(actual.returncode, 0)
            self.assertIn("synthetic replay recovered the failing input", actual.stdout + actual.stderr)
