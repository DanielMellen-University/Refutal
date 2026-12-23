"""Discover explicit top-level Kani proofs in one bounded Rust fixture."""

from .jsonio import InputError
from .kani_lex import rust_tokens
from .kani_options import harness_name

MAX_HARNESSES = 8
_MARKER = ("#", "[", "kani", "::", "proof", "]")
_OPEN = {"{": "}", "(": ")", "[": "]"}
_CLOSE = frozenset(_OPEN.values())
_FILE_MACROS = frozenset(("include", "include_str", "include_bytes", "env", "option_env"))


def _reject_out_of_scope(tokens: tuple[str, ...], i: int) -> None:
    if tokens[i] in _FILE_MACROS and tokens[i + 1:i + 2] == ("!",):
        raise InputError("Rust models cannot read other files or ambient environment through macros")
    if tokens[i:i + 2] == ("extern", "crate") or (
        tokens[i] == "mod" and tokens[i + 2:i + 3] == (";",)
    ):
        raise InputError("Rust models cannot import crates or external modules")
    if tokens[i:i + 3] == ("#", "!", "["):
        raise InputError("crate-wide Rust attributes are not supported in the standalone model")
    if tokens[i:i + 2] != ("#", "["):
        return
    attribute = tokens[i + 2:i + 3]
    if attribute and attribute[0] in ("cfg_attr", "path", "link", "should_panic"):
        raise InputError("Rust model uses an unsupported path, link, or verification-changing attribute")
    if tokens[i + 2:i + 4] == ("kani", "::") and tokens[i:i + len(_MARKER)] != _MARKER:
        raise InputError("only #[kani::proof] is supported; solver, stubs and bounds are not source-configurable")


def discover_harnesses(source: str) -> tuple[str, ...]:
    tokens = rust_tokens(source)
    required: list[str] = []
    found: list[str] = []
    for i, token in enumerate(tokens):
        _reject_out_of_scope(tokens, i)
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
