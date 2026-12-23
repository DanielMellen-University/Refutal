"""Fixed CBMC arguments for the local C model checker."""

from dataclasses import dataclass

from .jsonio import InputError

DEFAULT_UNWIND = 8
MAX_UNWIND = 128
DEFAULT_TIMEOUT = 30
MAX_TIMEOUT = 120
CHECKS = ("bounds", "pointer", "overflow", "assertions")
_FLAGS = {
    "bounds": ("--bounds-check",),
    "pointer": ("--pointer-check",),
    "overflow": ("--signed-overflow-check", "--unsigned-overflow-check"),
    "assertions": (),
}


@dataclass(frozen=True)
class CbmcOptions:
    unwind: int = DEFAULT_UNWIND
    checks: tuple[str, ...] = CHECKS
    timeout: int = DEFAULT_TIMEOUT

    def __post_init__(self) -> None:
        if type(self.unwind) is not int or not 1 <= self.unwind <= MAX_UNWIND:
            raise InputError(f"CBMC unwind must be an integer in [1, {MAX_UNWIND}]")
        if type(self.timeout) is not int or not 1 <= self.timeout <= MAX_TIMEOUT:
            raise InputError(f"CBMC timeout must be an integer in [1, {MAX_TIMEOUT}]")
        if (
            not isinstance(self.checks, tuple) or not self.checks
            or any(not isinstance(name, str) or name not in CHECKS for name in self.checks)
            or len(set(self.checks)) != len(self.checks)
        ):
            raise InputError("CBMC checks must select distinct values from " + ", ".join(CHECKS))

    def argv(self) -> tuple[str, ...]:
        flags = tuple(flag for name in CHECKS if name in self.checks for flag in _FLAGS[name])
        assertions = () if "assertions" in self.checks else ("--no-assertions",)
        return (
            "--json-ui", "--trace", "--all-properties", "--no-standard-checks",
            "--unwind", str(self.unwind), "--unwinding-assertions", *flags, *assertions, "model.c",
        )
