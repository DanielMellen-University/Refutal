from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.jsonio import InputError
from refutal.tlc_model import parse_tlc_model
from refutal.tlc_source import MAX_CONFIG_BYTES, MAX_SPEC_BYTES, TlcSource, read_tlc_source


def model_for(spec: bytes, config: bytes):
    return parse_tlc_model({
        "spec": "Toy.tla", "config": "Safe.cfg",
        "spec_sha256": sha256(spec).hexdigest(), "config_sha256": sha256(config).hexdigest(),
    })


class SourceTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.spec, self.config = b"---- MODULE Toy ----\n====", b"SPECIFICATION Spec\n"
        self.write(self.spec, self.config)

    def write(self, spec, config):
        (self.root / "Toy.tla").write_bytes(spec)
        (self.root / "Safe.cfg").write_bytes(config)

    def test_reads_two_exact_byte_sequences(self):
        model = model_for(self.spec, self.config)
        self.assertEqual(read_tlc_source(self.root, model), TlcSource(self.spec, self.config))

    def test_crlf_checkout_matches_lf_pin_and_returns_lf_bytes(self):
        spec_crlf = self.spec.replace(b"\n", b"\r\n")
        config_crlf = self.config.replace(b"\n", b"\r\n")
        self.write(spec_crlf, config_crlf)
        self.assertEqual(read_tlc_source(self.root, model_for(self.spec, self.config)),
                         TlcSource(self.spec, self.config))

    def test_raw_crlf_pin_still_matches_exact_bytes(self):
        spec_crlf = self.spec.replace(b"\n", b"\r\n")
        self.write(spec_crlf, self.config)
        self.assertEqual(read_tlc_source(self.root, model_for(spec_crlf, self.config)),
                         TlcSource(spec_crlf, self.config))

    def test_both_independent_pins_are_checked(self):
        model = model_for(self.spec, self.config)
        for spec, config, label in ((b"modified", self.config, "spec"), (self.spec, b"modified", "config")):
            with self.subTest(label=label), self.assertRaisesRegex(InputError, f"{label} .*SHA-256"):
                self.write(spec, config)
                read_tlc_source(self.root, model)

    def test_refuses_oversized_non_utf8_and_control_bytes(self):
        for spec, config, message in ((b"A" * (MAX_SPEC_BYTES + 1), self.config, "spec exceeds"),
                                      (self.spec, b"A" * (MAX_CONFIG_BYTES + 1), "config exceeds"),
                                      (b"\xff", self.config, "must be UTF-8"),
                                      (self.spec, b"A\x00", "control characters")):
            with self.subTest(message=message), self.assertRaisesRegex(InputError, message):
                self.write(spec, config)
                read_tlc_source(self.root, model_for(spec, config))

    def test_refuses_model_path_link(self):
        (self.root / "Copy.tla").write_bytes(self.spec)
        (self.root / "Toy.tla").unlink()
        try:
            (self.root / "Toy.tla").symlink_to("Copy.tla")
        except OSError:
            self.skipTest("filesystem does not allow symlinks")
        with self.assertRaises(InputError):
            read_tlc_source(self.root, model_for(self.spec, self.config))
