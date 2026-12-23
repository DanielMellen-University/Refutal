"""Lexical preflight for reviewed standalone TLA+ inputs, not a sandbox."""

from pathlib import PurePosixPath
import re

from .jsonio import InputError
from .tlc_model import TlcModel
from .tlc_source import TlcSource

_STANDARD = frozenset(("Naturals", "Integers", "FiniteSets", "Sequences", "Bags", "Reals"))
_HEADER = re.compile(r"(?m)^[ \t]*-{4,}[ \t]+MODULE[ \t]+([A-Za-z_][A-Za-z0-9_]*)[ \t]+-{4,}[ \t]*$")
_EXTENDS = re.compile(r"\bEXTENDS\s+([A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)*)")

# These directives can alter the meaning/shape of the captured result or
# depend on additional inputs. Refutal accepts the ordinary model subset.
_UNSUPPORTED_CONFIG = re.compile(r"\b(?:ALIAS|VIEW|SYMMETRY|POSTCONDITION|SPECIFICATION_OVERRIDE)\b")


def visible_tokens(source: str) -> str:
    """Remove comments and quoted text without joining adjacent tokens."""
    out = []
    i = depth = 0
    quoted = line = False
    while i < len(source):
        char = source[i]
        pair = source[i:i + 2]
        if line:
            line = char != "\n"
        elif depth:
            if pair in ("(*", "*)"):
                depth += 1 if pair == "(*" else -1
                out.append("  ")
                i += 2
                continue
        elif quoted:
            if char == "\\" and i + 1 < len(source):
                out.append("  ")
                i += 2
                continue
            if char == '"':
                quoted = False
            elif char == "\n":
                raise InputError("TLC input contains a newline in quoted text")
            out.append(" ")
            i += 1
            continue
        elif pair in ("(*", "\\*"):
            if pair == "(*":
                depth = 1
            else:
                line = True
            out.append("  ")
            i += 2
            continue
        elif char == '"':
            quoted = True
            out.append(" ")
            i += 1
            continue
        else:
            out.append(char)
            i += 1
            continue
        out.append("\n" if char == "\n" else " ")
        i += 1
    if depth or quoted:
        raise InputError("TLC input contains an unterminated comment or quoted string")
    return "".join(out)


def check_standalone(model: TlcModel, source: TlcSource) -> None:
    spec = visible_tokens(source.spec.decode("utf-8").replace("\r\n", "\n"))
    config = visible_tokens(source.config.decode("utf-8").replace("\r\n", "\n"))
    if _HEADER.findall(spec) != [PurePosixPath(model.spec).stem]:
        raise InputError("TLC requires one standalone module whose declaration matches its reviewed filename")
    if re.search(r"\bINSTANCE\b", spec):
        raise InputError("TLC standalone models cannot instantiate modules")
    extends = _EXTENDS.findall(spec)
    if len(extends) != len(re.findall(r"\bEXTENDS\b", spec)) or any(
        module.strip() not in _STANDARD for clause in extends for module in clause.split(",")
    ):
        raise InputError("TLC model may only extend supported bundled mathematical modules")
    if _UNSUPPORTED_CONFIG.search(config):
        raise InputError("TLC configuration uses a directive outside the standalone model subset")
    if re.search(r"\bCHECK_DEADLOCK\s+FALSE\b", config):
        raise InputError("TLC configuration must leave deadlock checking enabled")
