"""Small conservative token reader for standalone Rust harness discovery."""

import re

from .jsonio import InputError

MAX_TOKENS = 32_768
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*", re.ASCII)
_RAW = re.compile(r'(?:br|cr|r)(#{0,255})"')
_CHAR = re.compile(r"b?'(?:[^'\\\n]|\\(?:u\{[0-9A-Fa-f_]+\}|x[0-9A-Fa-f]{2}|[^\n]))'")


def _end_of_block(source: str, start: int) -> int:
    depth, index = 1, start + 2
    while index < len(source):
        if source.startswith("/*", index):
            depth += 1
            index += 2
        elif source.startswith("*/", index):
            depth -= 1
            index += 2
            if depth == 0:
                return index
        else:
            index += 1
    raise InputError("unterminated block comment in Rust model")


def _end_of_string(source: str, quote: int) -> int:
    index = quote + 1
    while index < len(source):
        if source[index] == '"':
            return index + 1
        index += 2 if source[index] == "\\" else 1
    raise InputError("unterminated string in Rust model")


def rust_tokens(source: str) -> tuple[str, ...]:
    tokens: list[str] = []
    index = 0
    while index < len(source):
        start = index
        c = source[index]
        if c.isspace():
            index += 1
            continue
        if source.startswith("//", index):
            stop = source.find("\n", index + 2)
            index = len(source) if stop == -1 else stop
            continue
        if source.startswith("/*", index):
            index = _end_of_block(source, index)
            continue

        raw = _RAW.match(source, index)
        char = _CHAR.match(source, index)
        if raw:
            terminator = '"' + raw.group(1)
            stop = source.find(terminator, raw.end())
            if stop == -1:
                raise InputError("unterminated raw string in Rust model")
            index, token = stop + len(terminator), "<literal>"
        elif char:
            index, token = char.end(), "<literal>"
        elif c == '"' or source.startswith(('b"', 'c"'), index):
            index, token = _end_of_string(source, index + (c != '"')), "<literal>"
        elif source.startswith("::", index):
            index, token = index + 2, "::"
        elif c == "'" and (lifetime := _IDENTIFIER.match(source, index + 1)):
            index, token = lifetime.end(), source[start:lifetime.end()]
        elif match := _IDENTIFIER.match(source, index):
            index, token = match.end(), match.group(0)
        else:
            index, token = index + 1, c
        tokens.append(token)
        if len(tokens) > MAX_TOKENS:
            raise InputError(f"Rust model exceeds {MAX_TOKENS} discovery tokens")
    return tuple(tokens)
