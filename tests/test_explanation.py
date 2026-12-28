import unittest

from refutal.explanation import Explanation, Location, Step, render


class ExplanationTests(unittest.TestCase):
    def test_ordinary_numbering_keeps_reported_index(self):
        explanation = Explanation("Queue bound", (
            Step("The trace recorded state 0."),
            Step("The bound failed at recorded step 3.", Location("queue.c", 14)),
        ))
        self.assertEqual(render(explanation), (
            "Queue bound\n1. The trace recorded state 0.\n"
            "2. The bound failed at recorded step 3. (queue.c:14)"
        ))

    def test_source_metadata_never_displays_host_or_traversal_paths(self):
        from refutal.explanation import label, location

        self.assertEqual(label("queue.bound.1"), "queue.bound.1")
        for unsafe in ("secret value", "name\nline", "x\x1b[2J", "a/b", "a" * 65):
            with self.subTest(unsafe=unsafe):
                self.assertEqual(label(unsafe), "unavailable")
        self.assertEqual(location("examples/queue.c", 14), Location("queue.c", 14))
        for unsafe in ("/home/account/file.c", "../file.c", "C:\\tmp\\file.c", "a//file.c"):
            with self.subTest(unsafe=unsafe):
                self.assertIsNone(location(unsafe, 14))
        self.assertIsNone(location("queue.c", True))
