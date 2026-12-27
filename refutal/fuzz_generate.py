"""Seeded input generation for the built-in structured fuzz runner."""

import random
import re

_TOKEN = re.compile(rb"[\x20-\x7e]{2,16}")
MAX_TOKENS = 64


_LITERAL = re.compile(rb"""["']((?:\\.|[^\\"'\\\n]){1,32})["']""")


def source_tokens(source: bytes) -> tuple[bytes, ...]:
    """Collect string and character literals from a harness as a mutation dictionary."""
    found: dict[bytes, None] = {}
    for match in _LITERAL.finditer(source):
        literal = match.group(1)
        found.setdefault(literal, None)
        unescaped = literal.replace(b"\\n", b"\n").replace(b"\\0", b"\0").replace(b"\\t", b"\t")
        if unescaped:
            found.setdefault(unescaped, None)
    for match in _TOKEN.finditer(source):
        found.setdefault(match.group(0), None)
    return tuple(found)[:MAX_TOKENS]


class InputGenerator:
    """Deterministic mutation schedule driven only by the configured seed."""

    def __init__(self, seed: int, max_len: int, tokens: tuple[bytes, ...] = ()) -> None:
        self.random = random.Random(seed)
        self.max_len = max_len
        self.tokens = tokens
        self.corpus: list[bytes] = [b""]
        self.count = 0

    def remember(self, data: bytes) -> None:
        if data not in self.corpus and len(self.corpus) < 256:
            self.corpus.append(data)

    def _clip(self, data: bytes) -> bytes:
        return data[: self.max_len]

    def next(self) -> bytes:
        index = self.count
        self.count += 1
        if index == 0:
            return b""
        if self.tokens and index <= len(self.tokens):
            return self._clip(self.tokens[index - 1])
        base = self.random.choice(self.corpus)
        choice = self.random.randrange(8)
        if choice == 0:
            data = bytes(self.random.randrange(256) for _ in range(self.random.randrange(1, self.max_len + 1)))
        elif choice == 1 and base:
            position = self.random.randrange(len(base))
            data = base[:position] + bytes([self.random.randrange(256)]) + base[position + 1:]
        elif choice == 2:
            position = self.random.randrange(len(base) + 1)
            data = base[:position] + bytes([self.random.randrange(256)]) + base[position:]
        elif choice == 3 and base:
            position = self.random.randrange(len(base))
            data = base[:position] + base[position + 1:]
        elif choice == 4 and self.tokens:
            token = self.random.choice(self.tokens)
            position = self.random.randrange(len(base) + 1)
            data = base[:position] + token + base[position:]
        elif choice == 5 and base:
            position = self.random.randrange(len(base))
            data = base[:position] + bytes([base[position] ^ (1 << self.random.randrange(8))]) + base[position + 1:]
        elif choice == 6 and self.tokens:
            data = self.random.choice(self.tokens) + base
        else:
            data = base + bytes(self.random.randrange(256) for _ in range(self.random.randrange(1, 5)))
        return self._clip(data)
