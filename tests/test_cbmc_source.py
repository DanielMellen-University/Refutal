import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.cbmc_model import parse_cbmc_model
from refutal.cbmc_source import read_pinned_source
from refutal.jsonio import InputError


class CbmcSourceTests(unittest.TestCase):
    def test_approved_bytes_must_match_and_stay_bounded(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "harness.c"
            data = b"int main(void) { return 0; }\n"
            source.write_bytes(data)
            model = parse_cbmc_model({"source": "harness.c", "sha256": hashlib.sha256(data).hexdigest()})
            self.assertEqual(read_pinned_source(root / "refutal.toml", model), data)
            with patch("refutal.cbmc_source.MAX_MODEL_BYTES", 4), self.assertRaisesRegex(InputError, "exceeds"):
                read_pinned_source(root / "refutal.toml", model)
            source.write_bytes(b"changed\n")
            with self.assertRaisesRegex(InputError, "reviewed pin"):
                read_pinned_source(root / "refutal.toml", model)

    def test_directory_and_symlink_are_not_model_sources(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            model = parse_cbmc_model({"source": "model.c", "sha256": "0" * 64})
            path = root / "model.c"
            path.mkdir()
            with self.assertRaisesRegex(InputError, "regular"):
                read_pinned_source(root / "refutal.toml", model)
            path.rmdir()
            other = root / "real.c"
            other.write_text("int main(void) { return 0; }", encoding="utf-8")
            try:
                path.symlink_to(other)
            except OSError:
                self.skipTest("this host does not allow test-created symlinks")
            with self.assertRaises(InputError):
                read_pinned_source(root / "refutal.toml", model)

    def test_crlf_checkout_matches_the_lf_pin(self):
        # A CRLF rewrite of the reviewed model is the same source, so it
        # must hash to the LF pin and read back as LF bytes.
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "harness.c"
            data = b"int main(void) { return 0; }\n"
            source.write_bytes(data.replace(b"\n", b"\r\n"))
            model = parse_cbmc_model({"source": "harness.c", "sha256": hashlib.sha256(data).hexdigest()})
            self.assertEqual(read_pinned_source(root / "refutal.toml", model), data)

    def test_raw_crlf_pin_is_accepted_exactly(self):
        # A pin recorded over CRLF bytes must keep matching those exact
        # bytes; normalization is only a fallback for LF pins.
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "harness.c"
            data = b"int main(void) { return 0; }\r\n"
            source.write_bytes(data)
            model = parse_cbmc_model({"source": "harness.c", "sha256": hashlib.sha256(data).hexdigest()})
            self.assertEqual(read_pinned_source(root / "refutal.toml", model), data)
