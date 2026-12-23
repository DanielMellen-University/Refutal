from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.repo_adapter import Command, Language
from refutal.repo_run import LocalAdapter, check_target, inspect_target
from refutal.repo_targets import get_target
from refutal.repo_tools import ToolSpec


def wiretap_source(root: Path) -> None:
    (root / "src").mkdir()
    (root / "CMakeLists.txt").write_text("fixture title", encoding="utf-8")
    (root / "src" / "test.c").write_text("int main(void) { return 0; }", encoding="utf-8")


class InspectTests(unittest.TestCase):
    def test_plan_pins_local_source_without_starting_builds(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            wiretap_source(root)
            plan = inspect_target(get_target("wiretap"), root, ".", "")
            self.assertEqual(plan.language, Language.C)
            self.assertEqual(plan.source.files, 2)
            self.assertEqual(len(plan.source.sha256), 64)
            self.assertEqual(plan.build[0][0], "cmake")
            self.assertEqual(plan.run[0][0], "ctest")
            self.assertIn("install CMake", plan.missing[0])
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["CMakeLists.txt", "src"])


    def test_adapter_stages_stop_on_failed_command(self):
        from unittest.mock import patch
        from refutal.repo_process import ProcessResult

        command = Command(ToolSpec("demo", "install demo"), ("--test",))
        with patch("refutal.repo_run.execute", return_value=ProcessResult((), 1, None, "failure")) as process:
            result = LocalAdapter._steps("run", (command, command), Path.cwd(), {"demo": Path("/tools/demo")}, {}, 5)
        self.assertEqual(process.call_count, 1)
        self.assertEqual(result[0].stage, "run")
        self.assertEqual(result[0].tool, "demo")
        self.assertEqual(result[0].exit_code, 1)
        self.assertEqual(result[0].output, "failure")


    def test_no_approval_stale_pins_and_missing_tools_have_distinct_results(self):
        with TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            wiretap_source(root)
            target = get_target("wiretap")
            not_approved = check_target(target, root, ".", None, {})
            self.assertEqual(not_approved.outcome, "skipped")
            self.assertEqual(not_approved.stages, ())
            old = inspect_target(target, root, ".", "").source
            (root / "src" / "test.c").write_text("changed", encoding="utf-8")
            changed = check_target(target, root, ".", old.sha256, {})
            self.assertEqual(changed.outcome, "error")
            self.assertIn("pin does not match", changed.reason)
            self.assertEqual(changed.stages, ())
            new = inspect_target(target, root, ".", "").source
            skipped = check_target(target, root, ".", new.sha256, {})
            self.assertEqual(skipped.outcome, "skipped")
            self.assertIn("cmake", skipped.reason)
            self.assertIn("install CMake", skipped.reason)
            self.assertEqual(skipped.stages, ())
            self.assertFalse((root / "build").exists())
