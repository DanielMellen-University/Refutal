import unittest

from refutal.cbmc_location import ModelLocation, model_location


class CbmcLocationTests(unittest.TestCase):
    def test_normalizes_paths_on_both_platforms(self):
        expected = ModelLocation("examples/harness.c", 12, "main")
        for path in ("model.c", "/tmp/private/model.c", r"C:\private\model.c", "examples/harness.c"):
            with self.subTest(path=path):
                self.assertEqual(model_location({
                    "file": path, "line": "12", "function": "main",
                }, "examples/harness.c"), expected)

    def test_system_source_and_bad_locations_are_not_published(self):
        for data in ([], {"file": "/opt/tools/assert.h", "line": 4}, {"file": "model.c", "line": True},
                     {"file": "model.c", "line": "9" * 100}):
            self.assertIsNone(model_location(data, "harness.c"))
        self.assertEqual(model_location({"file": "model.c", "line": 5, "function": "main\n"}, "harness.c"),
                         ModelLocation("harness.c", 5, None))
