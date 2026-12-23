"""Discover explicit top-level Kani proofs in one bounded Rust fixture."""

from .jsonio import InputError
from .kani_lex import rust_tokens
from .kani_options import harness_name

MAX_HARNESSES = 8
_MARKER = ("#", "[", "kani", "::", "proof", "]")
_OPEN = {"{": "}", "(": ")", "[": "]"}
_CLOSE = frozenset(_OPEN.values())


def discover_harnesses(source: str) -> tuple[str, ...]:
    tokens = rust_tokens(source)
    required: list[str] = []
    found: list[str] = []
    for i, token in enumerate(tokens):
        if tokens[i:i + len(_MARKER)] == _MARKER:
            if required:
                raise InputError("Kani proof harness must be a top-level Rust function")
            at = i + len(_MARKER)
            if tokens[at:at + 1] == ("pub",):
                at += 1
            function = tokens[at:at + 5]
            if len(function) != 5 or function[0] != "fn" or function[2:] != ("(", ")", "{"):
                raise InputError("Kani proof needs a plain non-generic zero-argument Rust function")
            name = harness_name(function[1])
            if name in found:
                raise InputError("duplicate Kani proof harness")
            found.append(name)
            if len(found) > MAX_HARNESSES:
                raise InputError(f"Kani models allow at most {MAX_HARNESSES} proof harnesses")

        if token in _OPEN:
            required.append(_OPEN[token])
        elif token in _CLOSE:
            if not required or required.pop() != token:
                raise InputError("unbalanced Rust model delimiters")
    if required:
        raise InputError("unbalanced Rust model delimiters")
    if not found:
        raise InputError("no explicit #[kani::proof] harnesses found in the Rust model")
    return tuple(found)
