from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.jsonio import InputError
from refutal.repo_adapter import Language
from refutal.repo_locate import detect, locate
from refutal.repo_targets import get_target


class LocateTests(unittest.TestCase):
    def test_source_markers_establish_compatible_language(self):
        with TemporaryDirectory() as temp:
            source = Path(temp)
            (source / "src").mkdir()
            (source / "CMakeLists.txt").touch()
            (source / "src" / "main.c").touch()
            recipe = get_target("wiretap").recipe
            self.assertEqual(detect(recipe, source), Language.C)
            self.assertEqual(locate(recipe, source), ("CMakeLists.txt", "src"))

    def test_wrong_checkout_and_wrong_marker_type_are_reported(self):
        with TemporaryDirectory() as temp:
            source = Path(temp)
            recipe = get_target("bedrock").recipe
            with self.assertRaisesRegex(InputError, "Cargo.toml"):
                detect(recipe, source)
            (source / "Cargo.toml").mkdir()
            with self.assertRaisesRegex(InputError, "wrong type"):
                locate(recipe, source)


    def test_generic_cmake_markers_do_not_misclassify_c_as_cpp(self):
        with TemporaryDirectory() as temp:
            source = Path(temp)
            (source / "src").mkdir()
            (source / "CMakeLists.txt").touch()
            (source / "src" / "main.c").touch()
            with self.assertRaisesRegex(InputError, r"no visible C\+\+ source"):
                detect(get_target("monolith").recipe, source)
