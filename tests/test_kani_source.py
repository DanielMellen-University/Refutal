import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.jsonio import InputError
from refutal.kani_model import parse_kani_model
from refutal.kani_source import read_kani_source


class KaniSourceTests(unittest.TestCase):
    def test_checks_exact_bytes_without_cargo_metadata(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fixture = root / "model.rs"
            source = b"#[kani::proof]\nfn check() {}\n"
            fixture.write_bytes(source)
            (root / "Cargo.toml").write_text("this cannot affect the read", encoding="utf-8")
            model = parse_kani_model({"source": fixture.name, "sha256": hashlib.sha256(source).hexdigest()})
            self.assertEqual(read_kani_source(root / "refutal.toml", model), source.decode())
            with patch("refutal.kani_source.MAX_RUST_BYTES", 4), self.assertRaisesRegex(InputError, "exceeds"):
                read_kani_source(root / "refutal.toml", model)
            fixture.write_bytes(b"changed\n")
            with self.assertRaisesRegex(InputError, "does not match"):
                read_kani_source(root / "refutal.toml", model)

    def test_crlf_checkout_matches_lf_pin_and_raw_crlf_pin(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fixture = root / "model.rs"
            source = b"#[kani::proof]\nfn check() {}\n"
            crlf = source.replace(b"\n", b"\r\n")
            fixture.write_bytes(crlf)
            lf_model = parse_kani_model(
                {"source": fixture.name, "sha256": hashlib.sha256(source).hexdigest()})
            self.assertEqual(read_kani_source(root / "refutal.toml", lf_model),
                             source.decode())
            raw_model = parse_kani_model(
                {"source": fixture.name, "sha256": hashlib.sha256(crlf).hexdigest()})
            self.assertEqual(read_kani_source(root / "refutal.toml", raw_model),
                             crlf.decode())

    def test_rejects_non_files_and_invalid_utf8(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            fixture = root / "model.rs"
            model = parse_kani_model({"source": fixture.name, "sha256": hashlib.sha256(b"\xff").hexdigest()})
            fixture.mkdir()
            with self.assertRaisesRegex(InputError, "regular"):
                read_kani_source(root / "refutal.toml", model)
            fixture.rmdir()
            fixture.write_bytes(b"\xff")
            with self.assertRaisesRegex(InputError, "UTF-8"):
                read_kani_source(root / "refutal.toml", model)
