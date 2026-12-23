from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.repo_adapter import Language
from refutal.repo_run import inspect_target
from refutal.repo_targets import get_target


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
