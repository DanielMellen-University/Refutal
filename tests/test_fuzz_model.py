import unittest

from refutal.fuzz_model import FuzzModel, parse_fuzz_model
from refutal.jsonio import InputError

SHA = "a" * 64


def model(**changes):
    raw = {"source": "harness.c", "sha256": SHA, "language": "c"}
    raw.update(changes)
    return raw


class FuzzModelTests(unittest.TestCase):
    def test_defaults_fix_seed_and_time_budget(self):
        parsed = parse_fuzz_model(model())
        self.assertEqual(parsed, FuzzModel("harness.c", SHA, "c", "auto", 1, 5, 64))

    def test_explicit_engine_seed_budget_and_length(self):
        parsed = parse_fuzz_model(model(engine="libfuzzer", seed=42, time_budget=9, max_len=16))
        self.assertEqual((parsed.engine, parsed.seed, parsed.time_budget, parsed.max_len), ("libfuzzer", 42, 9, 16))

    def test_language_suffixes(self):
        for language, source in (("cpp", "a/b.cpp"), ("cpp", "b.cc"), ("rust", "x.rs"), ("python", "p.py")):
            self.assertEqual(parse_fuzz_model(model(language=language, source=source)).source, source)
        for language, source in (("c", "x.cpp"), ("rust", "x.c"), ("python", "p.rs")):
            with self.assertRaises(InputError):
                parse_fuzz_model(model(language=language, source=source))

    def test_rejects_bad_paths_and_pins(self):
        for source in ("../x.c", "/x.c", "a\\x.c", "C:/x.c", "con.c", "", "a//b.c"):
            with self.assertRaises(InputError, msg=source):
                parse_fuzz_model(model(source=source))
        for digest in ("A" * 64, "a" * 63, 5):
            with self.assertRaises(InputError):
                parse_fuzz_model(model(sha256=digest))

    def test_rejects_unknown_fields_languages_and_engines(self):
        for raw in (model(extra=1), {"source": "x.c"}, model(language="go"), model(engine="honggfuzz"), []):
            with self.assertRaises(InputError):
                parse_fuzz_model(raw)

    def test_engine_must_match_language(self):
        for language, source, engine in (("rust", "x.rs", "libfuzzer"), ("python", "x.py", "afl"), ("c", "x.c", "cargo-fuzz")):
            with self.assertRaises(InputError):
                parse_fuzz_model(model(language=language, source=source, engine=engine))
        self.assertEqual(parse_fuzz_model(model(language="rust", source="x.rs", engine="cargo-fuzz")).engine, "cargo-fuzz")

    def test_bounds_on_seed_budget_and_length(self):
        for changes in ({"seed": -1}, {"seed": 2**31}, {"seed": True}, {"time_budget": 0}, {"time_budget": 121},
                        {"max_len": 0}, {"max_len": 4097}, {"max_len": "8"}):
            with self.assertRaises(InputError, msg=changes):
                parse_fuzz_model(model(**changes))
