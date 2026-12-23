"""Bounded options for one complete TLC model-checking attempt."""

from dataclasses import dataclass

from .jsonio import InputError

TLC_VERSION = "1.8.0"
DEFAULT_TIMEOUT = 30
MAX_TIMEOUT = 60


@dataclass(frozen=True)
class TlcOptions:
    timeout: int = DEFAULT_TIMEOUT

    def __post_init__(self) -> None:
        if type(self.timeout) is not int or not 1 <= self.timeout <= MAX_TIMEOUT:
            raise InputError(f"TLC timeout must be an integer in [1, {MAX_TIMEOUT}]")
