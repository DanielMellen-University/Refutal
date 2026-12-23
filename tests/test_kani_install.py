from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.kani_install import find_kani
from refutal.kani_options import KANI_VERSION


def create_installed_layout(base: Path) -> Path:
    release = base / f"kani-{KANI_VERSION}"
    for name in ("bin/kani-driver", "bin/kani-compiler", "bin/cbmc", "toolchain/bin/cargo", "toolchain/bin/rustc",
                 "library/kani/kani_lib.c", "rust-toolchain-version"):
        path = release / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("nightly-2026-01-01\n", encoding="ascii")
        path.chmod(0o700)
    return release


class KaniInstallTests(unittest.TestCase):
    def test_never_treats_a_cargo_kani_bootstrap_as_a_completed_install(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "cargo-kani").write_text("not installed", encoding="utf-8")
            config = root / "model"
            self.assertIsNone(find_kani(config, {"PATH": str(root), "KANI_HOME": str(root)}, platform="linux"))
            release = create_installed_layout(root)
            env = {"KANI_HOME": str(root)}
            found = find_kani(config, env, platform="linux")
            self.assertEqual(found.driver, release / "bin/kani-driver")
            self.assertEqual(found.cargo, release / "toolchain/bin/cargo")
            self.assertIsNone(find_kani(config, env, platform="win32"))
            self.assertIsNone(find_kani(root, env, platform="linux"))
            (release / "bin/cbmc").unlink()
            self.assertIsNone(find_kani(config, env, platform="linux"))
