"""The parser registry: which test types and file endings can be drawn."""

from collections.abc import Callable
from dataclasses import dataclass

from app.core.logging import get_logger
from app.modules.parsers.columns import parse_columns
from app.modules.parsers.common import MAX_BYTES, MIN_POINTS, Curve, ParseError
from app.modules.parsers.jcamp import parse_jcamp
from app.modules.parsers.ras import parse_ras
from app.modules.parsers.schemas import Spectrum
from app.modules.parsers.xrdml import parse_xrdml

__all__ = ["MAX_BYTES", "VERSION", "ParseError", "Parser", "Spectrum", "find", "parse"]

# Raise this when a parser changes, so that stored previews are built again.
VERSION = 1
MAX_PREVIEW_POINTS = 2000

Reader = Callable[[bytes], Curve]


@dataclass(frozen=True)
class Parser:
    read: Reader
    x_label: str
    y_label: str | None
    x_reversed: bool


def _xrd(read: Reader) -> Parser:
    return Parser(read, "2θ (°)", "Intensity (a.u.)", False)


def _ftir(read: Reader) -> Parser:
    return Parser(read, "Wavenumber (cm⁻¹)", None, True)


_TEXT = ("asc", "csv", "dat", "tsv", "txt", "xy")

_REGISTRY: dict[tuple[str, str], Parser] = {
    **{("XRD", ext): _xrd(parse_columns) for ext in (*_TEXT, "xye")},
    ("XRD", "xrdml"): _xrd(parse_xrdml),
    ("XRD", "ras"): _xrd(parse_ras),
    **{("FTIR", ext): _ftir(parse_columns) for ext in (*_TEXT, "dpt")},
    **{("FTIR", ext): _ftir(parse_jcamp) for ext in ("dx", "jcm", "jdx")},
}


def find(test_type_code: str, filename: str) -> Parser | None:
    _, dot, extension = filename.rpartition(".")
    return _REGISTRY.get((test_type_code, extension.lower())) if dot else None


def _downsample(x: list[float], y: list[float]) -> tuple[list[float], list[float]]:
    """Keeps the lowest and highest point of each slice, so that no peak disappears."""
    size = len(x)
    if size <= MAX_PREVIEW_POINTS:
        return x, y
    buckets = (MAX_PREVIEW_POINTS - 2) // 2
    keep = [0]
    for i in range(buckets):
        start = 1 + i * (size - 2) // buckets
        end = 1 + (i + 1) * (size - 2) // buckets
        span = range(start, end)
        keep += sorted({min(span, key=y.__getitem__), max(span, key=y.__getitem__)})
    keep.append(size - 1)
    return [x[i] for i in keep], [y[i] for i in keep]


def _spectrum(parser: Parser, curve: Curve) -> Spectrum:
    x, y = curve.x, curve.y
    if len(x) < MIN_POINTS:
        raise ParseError("not_a_spectrum")
    if x[0] > x[-1]:
        x, y = x[::-1], y[::-1]
    # Rounded exports repeat an x now and then. Anything worse is a different kind of table.
    repeats = 0
    for before, after in zip(x, x[1:], strict=False):
        if after < before:
            raise ParseError("not_a_spectrum")
        repeats += after == before
    if repeats > len(x) // 10:
        raise ParseError("not_a_spectrum")
    total = len(x)
    x, y = _downsample(x, y)
    return Spectrum(
        x=[float(f"{value:.7g}") for value in x],
        y=[float(f"{value:.7g}") for value in y],
        x_label=curve.x_label or parser.x_label,
        y_label=curve.y_label or parser.y_label,
        x_reversed=parser.x_reversed if curve.x_reversed is None else curve.x_reversed,
        points_total=total,
        scans=curve.scans,
    )


def parse(parser: Parser, data: bytes) -> Spectrum:
    """Raises ParseError and nothing else."""
    if len(data) > MAX_BYTES:
        raise ParseError("too_large")
    try:
        return _spectrum(parser, parser.read(data))
    except ParseError:
        raise
    except Exception as error:
        # A broken file is the user's data, not a fault to retry.
        get_logger().info("parse_failed", error=type(error).__name__)
        raise ParseError("unreadable") from None
