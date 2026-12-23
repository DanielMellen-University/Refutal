import unittest

from refutal.jsonio import InputError
from refutal.kani_model import parse_kani_model


class KaniModelTests(unittest.TestCase):
    def test_parses_only_the_reviewed_source_and_bounds(self):
        model = parse_kani_model({"source": "fixtures/sample.rs", "sha256": "1" * 64, "unwind": 6, "timeout": 15})
        self.assertEqual(model.source, "fixtures/sample.rs")
        self.assertEqual((model.options.unwind, model.options.timeout), (6, 15))

    def test_no_manifests_arbitrary_argv_or_host_paths(self):
        good = {"source": "fixture.rs", "sha256": "a" * 64}
        for field in (
            {"cargo": "Cargo.toml"}, {"flags": ["--tests"]}, {"source": "Cargo.toml"}, {"source": "/tmp/model.rs"},
            {"source": "../model.rs"}, {"source": "drive:model.rs"}, {"source": "aux.rs"},
            {"source": "win\\model.rs"}, {"source": "directory./model.rs"}, {"sha256": "A" * 64}, {"unwind": "3"},
        ):
            with self.subTest(field=field), self.assertRaises(InputError):
                parse_kani_model({**good, **field})
