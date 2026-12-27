import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from refutal.fuzz_model import parse_fuzz_model
from refutal.fuzz_source import MAX_HARNESS_BYTES, read_pinned_harness, verify_harness_bytes
from refutal.jsonio import InputError


class FuzzSourceTests(unittest.TestCase):
    def test_reads_matching_pin_and_rejects_changed_bytes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = b"int main(void) { return 0; }\n"
            (root / "h.c").write_bytes(data)
            config = root / "refutal.toml"
            good = parse_fuzz_model({"source": "h.c", "sha256": hashlib.sha256(data).hexdigest(), "language": "c"})
            self.assertEqual(read_pinned_harness(config, good), data)
            (root / "h.c").write_bytes(data + b" ")
            with self.assertRaises(InputError):
                read_pinned_harness(config, good)

    def test_missing_empty_and_oversized_sources_are_errors(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "refutal.toml"
            missing = parse_fuzz_model({"source": "none.c", "sha256": "0" * 64, "language": "c"})
            with self.assertRaises(InputError):
                read_pinned_harness(config, missing)
            (root / "empty.c").write_bytes(b"")
            with self.assertRaises(InputError):
                read_pinned_harness(config, parse_fuzz_model({"source": "empty.c", "sha256": hashlib.sha256(b"").hexdigest(), "language": "c"}))
            big = b"x" * (MAX_HARNESS_BYTES + 1)
            (root / "big.c").write_bytes(big)
            with self.assertRaises(InputError):
                read_pinned_harness(config, parse_fuzz_model({"source": "big.c", "sha256": hashlib.sha256(big).hexdigest(), "language": "c"}))

    @unittest.skipIf(os.name == "nt", "symlink creation needs privileges on Windows")
    def test_linked_harness_is_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "real.c").write_bytes(b"x")
            (root / "link.c").symlink_to(root / "real.c")
            model = parse_fuzz_model({"source": "link.c", "sha256": hashlib.sha256(b"x").hexdigest(), "language": "c"})
            with self.assertRaises(InputError):
                read_pinned_harness(root / "refutal.toml", model)

    def test_verify_harness_bytes(self):
        self.assertEqual(verify_harness_bytes(b"abc", hashlib.sha256(b"abc").hexdigest()), b"abc")
        with self.assertRaises(InputError):
            verify_harness_bytes(b"abd", hashlib.sha256(b"abc").hexdigest())
