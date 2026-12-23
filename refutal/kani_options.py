"""Fixed one-harness Kani invocation for approved standalone Rust models."""

from dataclasses import dataclass
import re

from .jsonio import InputError

KANI_VERSION = "0.69.0"
CRATE_NAME = "refutal_model"
EXPORT_NAME = "kani-result.json"
DEFAULT_UNWIND = 8
MAX_UNWIND = 64
DEFAULT_TIMEOUT = 90
MAX_TIMEOUT = 120
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,79}", re.ASCII)
_RUST_KEYWORDS = frozenset((
    "_", "as", "async", "await", "break", "const", "continue", "crate", "dyn", "else", "enum", "extern", "false",
    "fn", "for", "if", "impl", "in", "let", "loop", "match", "mod", "move", "mut", "pub", "ref", "return",
    "Self", "self", "static", "struct", "super", "trait", "true", "type", "unsafe", "use", "where", "while",
    "abstract", "become", "box", "do", "final", "gen", "macro", "override", "priv", "try", "typeof", "unsized",
    "virtual", "yield",
))


def harness_name(raw: object) -> str:
    if not isinstance(raw, str) or _IDENTIFIER.fullmatch(raw) is None or raw in _RUST_KEYWORDS:
        raise InputError("expected a plain portable Rust harness identifier")
    return raw


@dataclass(frozen=True)
class KaniOptions:
    unwind: int = DEFAULT_UNWIND
    timeout: int = DEFAULT_TIMEOUT

    def __post_init__(self) -> None:
        if type(self.unwind) is not int or not 1 <= self.unwind <= MAX_UNWIND:
            raise InputError(f"Kani unwind must be an integer in [1, {MAX_UNWIND}]")
        if type(self.timeout) is not int or not 1 <= self.timeout <= MAX_TIMEOUT:
            raise InputError(f"Kani timeout must be an integer in [1, {MAX_TIMEOUT}]")

    def argv(self, name: str) -> tuple[str, ...]:
        return (
            "kani", "--harness", harness_name(name), "--exact", "--unwind", str(self.unwind),
            "-Z", "export-json", "--export-json", EXPORT_NAME, "-Z", "concrete-playback",
            "--concrete-playback=print", "--output-format=regular",
        )
