"""What every format parser shares. Uploaded files are untrusted: everything is bounded."""

import math
from dataclasses import dataclass

from app.modules.parsers.schemas import ParseErrorCode

MAX_BYTES = 10 * 1024 * 1024
MAX_POINTS = 200_000
MIN_POINTS = 10
# Data lines are short; anything longer is a header or not a data file at all.
MAX_LINE = 1000


class ParseError(Exception):
    def __init__(self, code: ParseErrorCode) -> None:
        super().__init__(code)
        self.code: ParseErrorCode = code


@dataclass
class Curve:
    """A parsed scan in the order of the file. None labels fall back to the test type's."""

    x: list[float]
    y: list[float]
    x_label: str | None = None
    y_label: str | None = None
    x_reversed: bool | None = None
    scans: int = 1


def number(token: str) -> float | None:
    try:
        value = float(token)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def decode(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    if b"\x00" in data[:4096]:
        raise ParseError("binary")
    return data.decode("utf-8-sig", errors="replace")
