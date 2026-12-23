from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.jsonio import InputError, load_json


class JsonTests(unittest.TestCase):
    def test_strict_document_reads(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.json"
            path.write_bytes(b'{"label":"caf\xc3\xa9","state":[1,2]}')
            self.assertEqual(load_json(path), {"label": "café", "state": [1, 2]})
            for data, diagnostic in [
                (b'{"x":1,"x":2}', "duplicate"),
                (b'[NaN]', "non-finite"),
                (b'[1e999]', "non-finite"),
                (b'[\xff]', "utf-8"),
                (b'{"x":}', "Expecting value"),
            ]:
                with self.subTest(data=data):
                    path.write_bytes(data)
                    with self.assertRaisesRegex(InputError, diagnostic):
                        load_json(path)

    def test_file_size_is_bounded(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "too-large.json"
            path.write_bytes(b'["abc"]')
            with patch("refutal.jsonio.MAX_DOCUMENT_BYTES", 6):
                with self.assertRaisesRegex(InputError, "document exceeds 6 bytes"):
                    load_json(path)

    def test_special_paths_and_unbounded_integers_are_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(InputError, "regular file"):
                load_json(root)
            path = root / "integer.json"
            path.write_text("9" * 101, encoding="utf-8")
            with self.assertRaisesRegex(InputError, "exceeds 100 digits"):
                load_json(path)
