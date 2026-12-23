import unittest

from refutal.jsonio import InputError
from refutal.tlc_model import parse_tlc_model


MODEL = {
    "spec": "reviewed/Toy.tla", "spec_sha256": "a" * 64,
    "config": "reviewed/Safe.cfg", "config_sha256": "b" * 64,
}


class TlcModelTests(unittest.TestCase):
    def test_pins_two_independent_reviewed_files(self):
        model = parse_tlc_model({**MODEL, "timeout": 4})
        self.assertEqual((model.spec, model.config), ("reviewed/Toy.tla", "reviewed/Safe.cfg"))
        self.assertEqual((model.spec_sha256, model.config_sha256), ("a" * 64, "b" * 64))
        self.assertEqual(model.options.timeout, 4)

    def test_rejects_platform_paths_and_ambiguous_module_names(self):
        for spec in ("../Toy.tla", "C:/Toy.tla", "/Toy.tla", "foo\\Toy.tla", "CON.tla",
                     "./Toy.tla", "foo./Toy.tla", "-Toy.tla", "A.B.tla", "Toy.cfg"):
            with self.subTest(spec=spec), self.assertRaises(InputError):
                parse_tlc_model({**MODEL, "spec": spec})

    def test_rejects_digests_missing_pins_and_free_form_options(self):
        for update in ({"spec_sha256": "a" * 63}, {"config_sha256": "B" * 64}, {"command": ["java"]},
                       {"args": ["-continue"]}, {"timeout": True}):
            with self.subTest(update=update), self.assertRaises(InputError):
                parse_tlc_model({**MODEL, **update})
        with self.assertRaises(InputError):
            parse_tlc_model({key: val for key, val in MODEL.items() if key != "config_sha256"})
