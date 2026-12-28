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
