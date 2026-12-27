"""Deterministic delta minimization of a failing fuzz input."""

from typing import Callable

MAX_ATTEMPTS = 2000

FailureCheck = Callable[[bytes], bool]


def delta_minimize(data: bytes, fails: FailureCheck, max_attempts: int = MAX_ATTEMPTS) -> tuple[bytes, int]:
    """Shrink data while fails() stays true. Returns the result and the attempt count.

    Chunks are removed from the end toward the start, then chunk size halves,
    which is the classic ddmin reduction order without the complementary pass.
    """
    attempts = 0
    if not data or not fails(data):
        return data, attempts
    chunks = 2
    while len(data) >= 1 and attempts < max_attempts:
        size = max(1, -(-len(data) // chunks))
        reduced = False
        start = len(data) - size
        while start >= 0 and attempts < max_attempts:
            candidate = data[:start] + data[start + size:]
            attempts += 1
            if len(candidate) < len(data) and fails(candidate):
                data = candidate
                reduced = True
                chunks = max(2, chunks - 1)
                start = min(start, len(data)) - size
                continue
            start -= size
        if not reduced:
            if chunks >= len(data):
                break
            chunks = min(len(data), chunks * 2)
        if not data:
            break
    return data, attempts
