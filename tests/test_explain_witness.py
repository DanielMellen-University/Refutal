import unittest

from refutal.explain_witness import event_rows, witness_header
from refutal.jsonio import InputError


def witness(kind=None, *, step=0):
    raw = {
        "version": 1, "case": "queue-bound",
        "violation": {"step": step, "invariant": "queue.bound", "detail": "Private source detail"},
    }
    if kind is not None:
        raw["kind"] = kind
    return raw


class WitnessTests(unittest.TestCase):
    def test_common_witness_schema_rejects_malformed_records(self):
        raw = witness("cbmc")
        self.assertEqual(witness_header(raw)[:2], ("cbmc", "queue-bound"))
        for bad in ({**raw, "version": True}, {**raw, "kind": []}, witness(step=True), witness(step=-1)):
            with self.subTest(bad=bad), self.assertRaises(InputError):
                witness_header(bad)
        for bad in ([], [{}] * 257, [None]):
            with self.subTest(bad=bad[:3]), self.assertRaises(InputError):
                event_rows(bad)

    def test_observed_trace_uses_metadata_not_literal_state(self):
        from refutal.explain_witness import observed
        from refutal.explanation import render

        raw = witness(step=1)
        raw["states"] = [{"size": "not for display"}, {"size": 12345}]
        self.assertEqual(render(observed(raw, raw["case"], raw["violation"])), (
            "Observed trace: queue-bound\n"
            "1. The trace recorded state 0 with 1 field.\n"
            "2. The trace recorded state 1 with 1 field.\n"
            "3. The check queue.bound failed at recorded step 1."
        ))
        with self.assertRaises(InputError):
            observed(raw, raw["case"], {**raw["violation"], "step": 0})

    def test_observed_trace_at_10000_states_previews_without_refusing(self):
        from refutal.explain_witness import observed

        raw = witness(step=9_999)
        raw["states"] = [{"size": index} for index in range(10_000)]
        explanation = observed(raw, raw["case"], raw["violation"])
        sentences = [step.sentence for step in explanation.steps]
        self.assertIn("The trace recorded state 0 with 1 field.", sentences)
        self.assertIn("9744 recorded states in between are omitted from this preview.",
                      sentences)
        self.assertIn("The trace recorded state 9999 with 1 field.", sentences)
        self.assertIn("failed at recorded step 9999", sentences[-1])
        self.assertLessEqual(len(sentences), 258)
        raw["states"].append({"size": 10_000})
        with self.assertRaises(InputError):
            observed(raw, raw["case"], {**raw["violation"], "step": 10_000})

    def test_cbmc_describes_order_and_rejects_disagreement(self):
        from refutal.explain_witness import cbmc
        from refutal.explanation import render

        raw = witness("cbmc", step=2)
        raw["trace"] = [
            {"stepType": "input", "values": ["not for display"]},
            {"stepType": "assignment", "value": "not for display"},
            {"stepType": "failure", "property": "queue.bound"},
        ]
        self.assertEqual(render(cbmc(raw, raw["case"], raw["violation"])), (
            "CBMC: queue-bound\n1. CBMC recorded an input at step 0. The input contains 1 value; contents are omitted.\n"
            "2. CBMC recorded an assignment at step 1. The assigned value is omitted.\n"
            "3. The check queue.bound failed at recorded step 2."
        ))
        raw["trace"][-1]["property"] = "different"
        with self.assertRaises(InputError):
            cbmc(raw, raw["case"], raw["violation"])

    def test_cbmc_uses_only_reported_portable_file_and_line(self):
        from refutal.explain_witness import cbmc
        from refutal.explanation import render

        raw = witness("cbmc", step=1)
        raw["trace"] = [
            {"stepType": "assignment", "value": 1, "sourceLocation": {"file": "/private/name.c", "line": 2}},
            {"stepType": "failure", "property": "queue.bound",
             "sourceLocation": {"file": "fixture/queue.c", "line": 8}},
        ]
        self.assertEqual(render(cbmc(raw, raw["case"], raw["violation"])), (
            "CBMC: queue-bound\n1. CBMC recorded an assignment at step 0. The assigned value is omitted.\n"
            "2. The check queue.bound failed at recorded step 1. (queue.c:8)"
        ))

    def test_kani_known_failure_location_without_claiming_a_trace(self):
        from refutal.explain_witness import kani
        from refutal.explanation import render

        raw = witness("kani")
        raw["model"] = {"source": "fixture/queue.rs"}
        raw["failure"] = {"identifier": "queue.bound", "line": 11, "trace_available": False}
        result = render(kani(raw, raw["case"], raw["violation"]))
        self.assertEqual(result, (
            "Kani: queue-bound\n1. The witness contains no recorded trace.\n"
            "2. The check queue.bound failed at recorded step 0. (queue.rs:11)"
        ))
        raw["failure"]["identifier"] = "other"
        with self.assertRaises(InputError):
            kani(raw, raw["case"], raw["violation"])

    def test_kani_concrete_input_groups_are_counted_not_rendered(self):
        from refutal.explain_witness import kani
        from refutal.explanation import render

        raw = witness("kani")
        raw.update(model={}, failure={"identifier": "queue.bound", "trace_available": True}, bytes=[[111, 222]])
        self.assertEqual(render(kani(raw, raw["case"], raw["violation"])), (
            "Kani: queue-bound\n1. The witness reports trace availability but contains no ordered state changes.\n"
            "2. The witness contains 1 input group; contents are omitted.\n"
            "3. The check queue.bound failed at recorded step 0."
        ))

    def test_fuzz_projection_ignores_opaque_input_commands_and_failure_prose(self):
        from refutal.explain_witness import fuzz
        from refutal.explanation import render

        raw = witness("fuzz")
        raw["violation"]["invariant"] = "crash"
        raw.update(input_b64="opaque placeholder", replay_command=["not read"], source_b64="not read")
        self.assertEqual(render(fuzz(raw, raw["case"], raw["violation"])), (
            "Fuzz checker: queue-bound\n"
            "1. The saved result records a failing input; its contents and replay details are omitted.\n"
            "2. It does not record the intervening state changes or establish the cause.\n"
            "3. The check crash failed at recorded step 0."
        ))

    def test_tlc_reports_state_delta_counts_in_order(self):
        from refutal.explain_witness import tlc
        from refutal.explanation import render

        raw = witness("tlc", step=2)
        raw["classification"] = "invariant"
        raw["states"] = [
            {"index": 0, "changed": {"count": "0", "phase": "private"}},
            {"index": 1, "changed": {"count": "1"}},
            {"index": 2, "changed": {}},
        ]
        self.assertEqual(render(tlc(raw, raw["case"], raw["violation"])), (
            "TLC: queue-bound\n1. TLC recorded the initial state with 2 variables.\n"
            "2. TLC recorded 1 variable change at state 1.\n"
            "3. TLC recorded 0 variable changes at state 2.\n"
            "4. The check queue.bound failed at recorded step 2."
        ))
        raw["states"][1]["index"] = 2
        with self.assertRaises(InputError):
            tlc(raw, raw["case"], raw["violation"])

    def test_tlc_terminal_form_is_explicit_and_checked(self):
        from refutal.explain_witness import tlc
        from refutal.explanation import render

        raw = witness("tlc", step=1)
        raw.update(
            states=[{"index": 0, "changed": {"phase": "start"}}, {"index": 1, "changed": {}}],
            classification="liveness", terminal={"kind": "loop", "index": 0},
        )
        self.assertIn("TLC recorded a return to state 0.", render(tlc(raw, raw["case"], raw["violation"])))
        raw["terminal"] = {"kind": "stutter", "index": 1}
        self.assertIn("state 1 repeating without change.", render(tlc(raw, raw["case"], raw["violation"])))
        raw["terminal"]["index"] = 0
        with self.assertRaises(InputError):
            tlc(raw, raw["case"], raw["violation"])

    def test_tlc_temporal_property_sentinel_is_a_known_category_only_for_liveness(self):
        from refutal.explain_witness import tlc
        from refutal.explanation import render

        raw = witness("tlc")
        raw["violation"]["invariant"] = "temporal properties"
        raw["states"] = [{"index": 0, "changed": {"count": "0"}}]
        raw.update(classification="liveness", terminal={"kind": "stutter", "index": 0})
        self.assertIn("TLC recorded a temporal-properties failure at step 0.",
                      render(tlc(raw, raw["case"], raw["violation"])))
        raw["violation"]["invariant"] = "arbitrary text"
        self.assertNotIn("arbitrary text", render(tlc(raw, raw["case"], raw["violation"])))
        raw["violation"]["invariant"] = "temporal properties"
        raw.update(classification="property", terminal=None)
        self.assertNotIn("temporal-properties failure", render(tlc(raw, raw["case"], raw["violation"])))
