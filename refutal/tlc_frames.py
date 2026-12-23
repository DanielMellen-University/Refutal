"""Parse complete TLC tool-mode messages, not human-readable substrings."""

from dataclasses import dataclass
import re

from .jsonio import InputError
from .repo_process import MAX_OUTPUT_BYTES

_START = re.compile(r"@!@!@STARTMSG ([0-9]{4}):([0-4]) @!@!@")
_END = re.compile(r"@!@!@ENDMSG ([0-9]{4}) @!@!@")
MAX_FRAMES = 1024


@dataclass(frozen=True)
class TlcFrame:
    code: int
    severity: int
    body: str


def parse_frames(output: str) -> tuple[TlcFrame, ...]:
    if len(output.encode("utf-8")) > MAX_OUTPUT_BYTES:
        raise InputError("TLC output exceeds the frame input limit")
    if "\ufffd" in output or any(ord(c) < 32 and c not in "\r\n\t" for c in output):
        raise InputError("TLC output contains invalid text or control characters")
    start = None
    body: list[str] = []
    result: list[TlcFrame] = []
    for line in output.replace("\r\n", "\n").split("\n"):
        if "\r" in line:
            raise InputError("TLC output contains an isolated carriage return")
        opening, closing = _START.fullmatch(line), _END.fullmatch(line)
        if opening is not None:
            if start is not None:
                raise InputError("TLC tool frames cannot nest")
            start = int(opening[1]), int(opening[2])
        elif closing is not None:
            if start is None or int(closing[1]) != start[0]:
                raise InputError("TLC tool frame end does not match its opening")
            result.append(TlcFrame(*start, "\n".join(body).rstrip("\n")))
            if len(result) > MAX_FRAMES:
                raise InputError("TLC generated too many tool frames")
            start, body = None, []
        elif line.startswith(("@!@!@STARTMSG", "@!@!@ENDMSG")):
            raise InputError("TLC tool output contains a malformed frame marker")
        elif start is not None:
            body.append(line)
    if start is not None or not result:
        raise InputError("TLC did not emit complete tool-mode messages")
    return tuple(result)
