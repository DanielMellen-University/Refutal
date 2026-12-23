import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.cbmc_model import parse_cbmc_model
from refutal.cbmc_process import find_cbmc, invoke_cbmc
from refutal.repo_process import ProcessResult


class CbmcProcessTests(unittest.TestCase):
    def test_missing_or_checkout_local_tools_are_not_used(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            tool = root / ("cbmc.exe" if os.name == "nt" else "cbmc")
            tool.write_text("not an executable tool", encoding="utf-8")
            tool.chmod(0o700)
            self.assertIsNone(find_cbmc(root, ""))
            self.assertIsNone(find_cbmc(root, str(root)))

    def test_executes_fixed_argv_in_private_scratch_with_only_model_bytes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            model_file = root / "fixture.c"
            data = b"int main(void) { return 0; }\n"
            model_file.write_bytes(data)
            project_tool = root / "unrelated-build-script"
            project_tool.write_text("not part of this job", encoding="utf-8")
            model = parse_cbmc_model({"source": model_file.name, "sha256": hashlib.sha256(data).hexdigest()})
            tool = root.parent / "configured-tools" / "cbmc"

            def fake_execute(argv, cwd, env, timeout):
                self.assertTrue(Path(argv[0]).is_absolute())
                self.assertEqual(argv[-1], "model.c")
                self.assertEqual((cwd / "model.c").read_bytes(), data)
                self.assertFalse(cwd.is_relative_to(root))
                self.assertFalse((cwd / project_tool.name).exists())
                self.assertNotIn("REFUTAL_TEST_TOKEN", env)
                self.assertNotIn(str(root), env["PATH"].split(os.pathsep))
                self.assertEqual(timeout, 30)
                return ProcessResult(argv, 0, None, "synthetic output")

            with patch("refutal.cbmc_process.execute", side_effect=fake_execute) as invoked:
                result = invoke_cbmc(root / "refutal.toml", model, tool, {
                    "PATH": str(root), "TMPDIR": str(root), "REFUTAL_TEST_TOKEN": "not-inherited",
                })
            self.assertEqual(result.exit_code, 0)
            invoked.assert_called_once()
            self.assertEqual(set(p.name for p in root.iterdir()), {model_file.name, project_tool.name})
