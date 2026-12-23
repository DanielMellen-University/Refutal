from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from refutal.jsonio import InputError
from refutal.tlc_install import JAR_PATH, JAR_PIN, find_tlc, _read_jar


class TlcInstallTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()
        self.model, self.tools = root / "models", root / "tools"
        for directory in (self.model, self.tools):
            directory.mkdir()
        self.java = self.tools / "java.exe"
        self.java.write_text("not executed", encoding="utf-8")
        self.jar = self.tools / "tlc.jar"
        self.jar.write_bytes(b"PK\x03\x04fixture")
        self.digest = sha256(self.jar.read_bytes()).hexdigest()
        self.env = {JAR_PATH: str(self.jar), JAR_PIN: self.digest, "PATH": str(self.tools)}

    def test_no_jar_or_java_skips(self):
        self.assertIsNone(find_tlc(self.model, {}))
        with patch("refutal.tlc_install.which", return_value=None):
            self.assertIsNone(find_tlc(self.model, self.env))
        with patch("refutal.tlc_install.which", return_value=str(self.java)):
            self.jar.unlink()
            self.assertIsNone(find_tlc(self.model, self.env))

    def test_requires_explicit_digest_and_exact_jar(self):
        with self.assertRaisesRegex(InputError, "set both"):
            find_tlc(self.model, {JAR_PATH: str(self.jar)})
        with patch("refutal.tlc_install.which", return_value=str(self.java)):
            found = find_tlc(self.model, self.env)
            self.assertEqual(found.jar, self.jar.read_bytes())
            self.assertEqual(found.jar_sha256, self.digest)
            with self.assertRaisesRegex(InputError, "reviewed SHA-256"):
                find_tlc(self.model, {**self.env, JAR_PIN: "0" * 64})

    def test_refuses_relative_jar_and_source_java(self):
        with self.assertRaisesRegex(InputError, "absolute"):
            _read_jar(Path("java.jar"), self.digest)
        local_java = self.model / "java.exe"
        local_java.write_text("untrusted", encoding="utf-8")
        with patch("refutal.tlc_install.which", return_value=str(local_java)), self.assertRaisesRegex(InputError, "outside"):
            find_tlc(self.model, self.env)
