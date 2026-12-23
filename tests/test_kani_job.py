import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.jsonio import InputError
from refutal.kani_install import find_kani
from refutal.kani_job import prepare_job

from test_kani_install import create_installed_layout


class KaniJobTests(unittest.TestCase):
    def test_creates_only_a_generated_crate_and_forces_offline_driver_dispatch(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            config, job = root / "model", root / "job"
            config.mkdir()
            job.mkdir()
            (config / "Cargo.toml").write_text("build = 'should not be opened'", encoding="utf-8")
            create_installed_layout(root)
            installation = find_kani(config, {"KANI_HOME": str(root)}, platform="linux")
            source = "#[kani::proof]\nfn check() {}\r\n"
            with patch.object(Path, "symlink_to") as link:
                prepared = prepare_job(job, source, installation, config, {
                    "PATH": str(config), "CARGO_NET_OFFLINE": "false", "REFUTAL_PRIVATE_TOKEN": "not-inherited",
                })
            link.assert_called_once_with(installation.driver)
            self.assertEqual((job / "src/lib.rs").read_bytes(), source.encode())
            self.assertIn("build = false", (job / "Cargo.toml").read_text(encoding="utf-8"))
            self.assertFalse((job / "build.rs").exists())
            self.assertEqual(prepared.env["CARGO_NET_OFFLINE"], "true")
            self.assertEqual(prepared.env["PATH"].split(os.pathsep)[0], str(job / "subcommands"))
            self.assertNotIn(str(config), prepared.env["PATH"].split(os.pathsep))
            self.assertNotIn("REFUTAL_PRIVATE_TOKEN", prepared.env)

    def test_refuses_to_run_under_an_inherited_cargo_configuration(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            job = root / "job"
            job.mkdir()
            (root / ".cargo").mkdir()
            (root / ".cargo/config.toml").write_text("do not read", encoding="utf-8")
            with self.assertRaisesRegex(InputError, "external Cargo configuration"):
                prepare_job(job, "", None, root, {})
            self.assertFalse((job / "Cargo.toml").exists())
