"""Publish model-relative locations instead of leaking host paths."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ModelLocation:
    file: str
    line: int
    function: str | None


def model_location(raw: Any, source: str) -> ModelLocation | None:
    if not isinstance(raw, dict):
        return None
    file, line, function = (raw.get(key) for key in ("file", "line", "function"))
    if not isinstance(file, str) or (file != source and file.replace("\\", "/").rsplit("/", 1)[-1] != "model.c"):
        return None
    if type(line) is str and line.isascii() and line.isdecimal() and len(line) <= 7:
        line = int(line)
    if type(line) is not int or not 1 <= line <= 1_000_000:
        return None
    if not isinstance(function, str) or not function or len(function) > 120 or not function.isprintable():
        function = None
    return ModelLocation(source, line, function)
