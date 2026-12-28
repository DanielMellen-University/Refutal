import unittest
from unittest.mock import patch

from refutal.explain_result import explain_result
from refutal.jsonio import InputError


class ExplainResultTests(unittest.TestCase):
    def test_dispatch_by_saved_kind_does_not_call_replay(self):
        witness = {
            "version": 1, "kind": "fuzz", "case": "demo",
            "input_b64": "opaque fixture",
            "violation": {"step": 0, "invariant": "crash", "detail": "not rendered"},
        }
        with patch("refutal.witness.replay", side_effect=AssertionError("never call replay")) as replay:
            self.assertIn("Fuzz checker: demo", explain_result(witness, check="demo"))
            replay.assert_not_called()
        with self.assertRaisesRegex(InputError, "no matching check"):
            explain_result(witness, check="another")
