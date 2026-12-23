import unittest

from refutal.config import parse_config
from refutal.jsonio import InputError


class CbmcConfigTests(unittest.TestCase):
    def config(self, repo="DanielMellen-University/Wiretap", adapter="cbmc"):
        return {
            "version": 1,
            "targets": [{"name": "model", "repo": repo}],
            "checks": [{"name": "bounded", "target": "model", "adapter": adapter, "cbmc": {
                "source": "fixture.c", "sha256": "a" * 64, "unwind": 5,
            }}],
        }

    def test_config_records_resolved_model_settings_without_running(self):
        record, = parse_config(self.config())
        self.assertEqual(record.case.adapter, "cbmc")
        self.assertEqual(record.cbmc.options.unwind, 5)
        self.assertEqual(record.cbmc.source, "fixture.c")

    def test_only_declared_c_repos_support_model_settings(self):
        for cfg in (self.config("example/foreign"), self.config(adapter="trace")):
            with self.assertRaisesRegex(InputError, "Relic or Wiretap C target"):
                parse_config(cfg)

    def test_planned_adapter_configuration_remains_readable(self):
        cfg = self.config()
        cfg["checks"][0].pop("cbmc")
        record, = parse_config(cfg)
        self.assertIsNone(record.cbmc)
