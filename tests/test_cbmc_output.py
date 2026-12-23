import json
import unittest

from refutal.cbmc_output import decode_cbmc_output
from refutal.jsonio import InputError

PROPERTY_ROW = {"property": "main.assertion.1", "description": "small value", "status": "SUCCESS",
                "sourceLocation": {"file": "model.c", "line": "8", "function": "main"}}


def transcript(rows, verdict="success"):
    return json.dumps([{"program": "CBMC 6.0.0"}, {"messageType": "STATUS-MESSAGE", "messageText": "Solving"},
                       {"result": rows}, {"cProverStatus": verdict}])


class CbmcOutputTests(unittest.TestCase):
    def test_uses_structured_verdict_and_model_locations(self):
        output = decode_cbmc_output(transcript([PROPERTY_ROW]), "examples/pass.c")
        self.assertEqual(output.program, "CBMC 6.0.0")
        self.assertEqual(output.status, "success")
        self.assertEqual(output.properties[0].location.file, "examples/pass.c")
        self.assertEqual(output.properties[0].status, "SUCCESS")

    def test_malformed_incomplete_and_duplicate_rows_are_not_verdicts(self):
        for document in (
            "CBMC: VERIFICATION SUCCESSFUL", '[]', '[{"program":"CBMC 6"}]',
            transcript([PROPERTY_ROW, PROPERTY_ROW]),
            transcript([{**PROPERTY_ROW, "status": "MAYBE"}]),
            transcript([PROPERTY_ROW])[:-1],
            '[{"messageType":"ERROR"}]',
            '[{"program":"x","program":"y"}]',
        ):
            with self.subTest(document=document[:50]), self.assertRaises(InputError):
                decode_cbmc_output(document, "model.c")
