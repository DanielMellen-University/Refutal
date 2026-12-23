from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.jsonio import InputError
from refutal.kani_install import find_kani
from refutal.kani_options import EXPORT_NAME, KaniOptions
from refutal.kani_process import invoke_kani, read_export
from refutal.repo_process import ProcessResult

from test_kani_install import create_installed_layout


class KaniProcessTests(unittest.TestCase):
    def test_one_bounded_harness_uses_an_actual_cargo_subcommand_argv(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            config = base / "fixture"
            config.mkdir()
            create_installed_layout(base)
            tools = find_kani(config, {"KANI_HOME": str(base)}, platform="linux")

            def simulate(argv, cwd, env, timeout):
                self.assertEqual(argv[:5], (str(tools.cargo), "kani", "--harness", "proof", "--exact"))
                self.assertEqual(timeout, 7)
                self.assertFalse(cwd.is_relative_to(config))
                self.assertEqual(env["CARGO_NET_OFFLINE"], "true")
                (cwd / EXPORT_NAME).write_text('{"structured":true}', encoding="utf-8")
                return ProcessResult(argv, 0, None, "not a verdict")

            with patch.object(Path, "symlink_to"), patch("refutal.kani_process.execute", side_effect=simulate) as proc:
                result = invoke_kani(config, "#[kani::proof] fn proof() {}", "proof", KaniOptions(timeout=7), tools, {})
                proc.assert_called_once()
            self.assertEqual(result.export, {"structured": True})

    def test_export_is_size_limited_and_must_be_complete_strict_json(self):
        with TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            with self.assertRaisesRegex(InputError, "did not write"):
                read_export(home)
            path = home / EXPORT_NAME
            path.write_text('{"dup":1,"dup":2}', encoding="utf-8")
            with self.assertRaisesRegex(InputError, "complete valid JSON"):
                read_export(home)
            with patch("refutal.kani_process.MAX_EXPORT_BYTES", 3), self.assertRaisesRegex(InputError, "byte limit"):
                read_export(home)
