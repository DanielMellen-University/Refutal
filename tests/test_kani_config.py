import unittest

from refutal.config import parse_config
from refutal.jsonio import InputError


def kani_config(repo="DanielMellen-University/Bedrock"):
    return {"version": 1, "targets": [{"name": "fixture", "repo": repo}], "checks": [{
        "name": "bounded-rust", "target": "fixture", "adapter": "kani",
        "kani": {"source": "fixture.rs", "sha256": "a" * 64, "unwind": 3},
    }]}


class KaniConfigTests(unittest.TestCase):
    def test_accepts_a_declarative_model_for_each_rust_target(self):
        for repo in ("Bedrock", "Ballot", "Silicon"):
            check, = parse_config(kani_config("DanielMellen-University/" + repo))
            self.assertEqual(check.kani.options.unwind, 3)
            self.assertIsNone(check.cbmc)

    def test_does_not_turn_other_targets_or_planned_entries_into_actions(self):
        with self.assertRaisesRegex(InputError, "Rust target"):
            parse_config(kani_config("DanielMellen-University/Wiretap"))
        cfg = kani_config()
        cfg["checks"][0].pop("kani")
        check, = parse_config(cfg)
        self.assertIsNone(check.kani)
