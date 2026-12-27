import unittest

from refutal.fuzz_generate import InputGenerator, source_tokens


class FuzzGenerateTests(unittest.TestCase):
    def test_same_seed_gives_same_inputs(self):
        left = InputGenerator(11, 32, (b"BUG!",))
        right = InputGenerator(11, 32, (b"BUG!",))
        self.assertEqual([left.next() for _ in range(200)], [right.next() for _ in range(200)])

    def test_different_seeds_diverge(self):
        left = InputGenerator(1, 32)
        right = InputGenerator(2, 32)
        self.assertNotEqual([left.next() for _ in range(50)], [right.next() for _ in range(50)])

    def test_inputs_respect_max_len_and_start_with_empty_and_tokens(self):
        generator = InputGenerator(3, 4, (b"BUG!", b"longer-token"))
        first = [generator.next() for _ in range(40)]
        self.assertEqual(first[0], b"")
        self.assertEqual(first[1], b"BUG!")
        self.assertEqual(first[2], b"long")
        self.assertTrue(all(len(item) <= 4 for item in first))

    def test_source_tokens_include_string_literals(self):
        tokens = source_tokens(b'if (memcmp(d, "BUG!", 4) == 0) abort();\nif (c == \'Z\') {}')
        self.assertIn(b"BUG!", tokens)
        self.assertIn(b"Z", tokens)
        self.assertEqual(source_tokens(b'x "BUG!"'), source_tokens(b'x "BUG!"'))

    def test_remember_keeps_unique_corpus_entries(self):
        generator = InputGenerator(1, 8)
        generator.remember(b"ab")
        generator.remember(b"ab")
        self.assertEqual(generator.corpus, [b"", b"ab"])
