import unittest

from refutal.config import parse_config
from refutal.jsonio import InputError

from test_tlc_model import MODEL


CONFIG = {"version": 1, "targets": [{"name": "toy", "repo": "local/toy"}]}


class ConfiguredTlcTests(unittest.TestCase):
    def test_declares_a_local_model_without_command(self):
        (check,) = parse_config({**CONFIG, "checks": [{"name": "safe", "adapter": "tla", "target": "toy", "tla": MODEL}]})
        self.assertEqual(check.case.adapter, "tla")
        self.assertEqual(check.target, "local/toy")
        self.assertEqual(check.tla.config, MODEL["config"])

    def test_adapter_only_entry_remains_unavailable(self):
        (check,) = parse_config({**CONFIG, "checks": [{"name": "planned", "adapter": "tla", "target": "toy"}]})
        self.assertIsNone(check.tla)

    def test_other_adapters_cannot_carry_tlc_parameters(self):
        for adapter in ("cbmc", "kani", "trace", "fuzz"):
            with self.subTest(adapter=adapter), self.assertRaisesRegex(InputError, "require the tla adapter"):
                parse_config({**CONFIG, "checks": [{"name": "wrong", "adapter": adapter, "target": "toy", "tla": MODEL}]})
