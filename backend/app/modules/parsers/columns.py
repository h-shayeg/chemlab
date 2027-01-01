"""Two-column text exports (CSV, TSV, XY, DPT, ...): x first, then the signal."""

import re
from collections.abc import Iterator
from io import StringIO

from app.modules.parsers.common import MAX_LINE, MAX_POINTS, Curve, ParseError, decode, number

_DECIMAL_COMMA = re.compile(r"[+-]?\d+,\d+")
_HARD_SEPARATOR = re.compile(r"[;\t]")
_ANY_SEPARATOR = re.compile(r"[,\s]+")


def _dotted(token: str) -> str:
    return token.replace(",", ".") if _DECIMAL_COMMA.fullmatch(token) else token


def _tokens(line: str) -> list[str]:
    if _HARD_SEPARATOR.search(line):
        # Here a comma can only be a decimal mark.
        return [_dotted(part.strip(' "')) for part in _HARD_SEPARATOR.split(line)]
    parts = line.split()
    # "10,02 1523": two columns with a decimal comma. "10, 200" ends with the separator.
    if len(parts) >= 2 and not parts[0].endswith(",") and _DECIMAL_COMMA.fullmatch(parts[0]):
        return [_dotted(part) for part in parts]
    return [part.strip('"') for part in _ANY_SEPARATOR.split(line)]


def _lines(text: str) -> Iterator[str]:
    for line in StringIO(text, newline=None):
        stripped = line.strip()
        if stripped:
            yield stripped


def _y_label(header: str) -> str | None:
    lowered = header.lower()
    if "%t" in lowered or "transmi" in lowered:
        return "Transmittance (%)" if "%" in lowered else "Transmittance"
    if "absorb" in lowered:
        return "Absorbance"
    return None


def parse_columns(data: bytes) -> Curve:
    """Keeps the longest unbroken block of number rows; headers and footers are skipped."""
    xs: list[float] = []
    ys: list[float] = []
    best: tuple[list[float], list[float]] = (xs, ys)
    header: list[str] = []
    rows = 0
    for line in _lines(decode(data)):
        pair: tuple[float, float] | None = None
        if len(line) <= MAX_LINE:
            tokens = _tokens(line)
            if len(tokens) >= 2:
                x, y = number(tokens[0]), number(tokens[1])
                if x is not None and y is not None:
                    pair = (x, y)
        if pair is None:
            if len(xs) > len(best[0]):
                best = (xs, ys)
            if rows == 0 and len(header) < 50:
                header.append(line[:MAX_LINE])
            if xs:
                xs, ys = [], []
            continue
        rows += 1
        if rows > MAX_POINTS:
            raise ParseError("too_many_points")
        xs.append(pair[0])
        ys.append(pair[1])
    if len(xs) > len(best[0]):
        best = (xs, ys)
    # A hole in the middle would silently cut the spectrum short.
    if len(best[0]) < rows * 0.9:
        raise ParseError("not_a_spectrum")
    return Curve(x=best[0], y=best[1], y_label=_y_label(" ".join(header)))
