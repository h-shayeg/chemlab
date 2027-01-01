"""JCAMP-DX, the exchange format of infrared spectra, compressed (ASDF) or not."""

import re
from collections.abc import Iterator
from io import StringIO

from app.modules.parsers.common import MAX_LINE, MAX_POINTS, Curve, ParseError, decode, number

# ASDF: the first digit is folded into a letter that also says what the number means.
_SQUEEZED = {char: str(i) for i, char in enumerate("@ABCDEFGHI")}
_SQUEEZED |= {char: f"-{i}" for i, char in enumerate("abcdefghi", 1)}
_DIFFERENCE = {char: str(i) for i, char in enumerate("%JKLMNOPQR")}
_DIFFERENCE |= {char: f"-{i}" for i, char in enumerate("jklmnopqr", 1)}
_DUPLICATE = {char: str(i) for i, char in enumerate("STUVWXYZs", 1)}

_TOKEN = re.compile(
    r"\s*,?\s*(?:([@A-Ia-i%J-Rj-rS-Zs])(\d*(?:\.\d*)?)|([+-]?(?:\d+(?:\.\d*)?|\.\d+)))"
)
# Letters that cannot be part of a plain number such as 1.5E+03.
_COMPRESSED = re.compile(r"[@%A-DF-Za-df-z]|[Ee](?![+-])")


def _records(text: str) -> Iterator[tuple[str, str]]:
    """(label, line) pairs: the label's own value first, then the lines under it."""
    label = ""
    for raw in StringIO(text, newline=None):
        line = raw.split("$$", 1)[0].strip()
        if line.startswith("##"):
            name, _, value = line[2:].partition("=")
            label = re.sub(r"[ \-_/]", "", name).upper()
            yield label, value.strip()
        elif line and label:
            yield label, line


def _value(token: str) -> float:
    value = number(token)
    if value is None:
        raise ParseError("unreadable")
    return value


class _Ordinates:
    """Decodes the lines of an (X++(Y..Y)) table."""

    def __init__(self) -> None:
        self.values: list[float] = []
        # The last difference, while the previous item was one.
        self._step: float | None = None

    def _append(self, value: float) -> None:
        if len(self.values) >= MAX_POINTS:
            raise ParseError("too_many_points")
        self.values.append(value)

    def add_line(self, line: str) -> None:
        if len(line) > MAX_LINE:
            raise ParseError("unreadable")
        # After a difference, the next line starts by repeating the last point.
        check = self._step is not None
        self._step = None
        if not _COMPRESSED.search(line):
            parts = line.replace(",", " ").split()
            numbers = [number(part) for part in parts]
            if all(value is not None for value in numbers):
                for part in parts[1:]:
                    self._append(_value(part))
                return
        position = 0
        index = 0
        while position < len(line):
            match = _TOKEN.match(line, position)
            if match is None:
                raise ParseError("unreadable")
            position = match.end()
            letter, digits, plain = match.groups()
            index += 1
            if index == 1:
                continue  # the line's x value
            if check:
                check = False
                value = _value(plain if plain else _SQUEEZED.get(letter, "?") + digits)
                if not self.values or abs(value - self.values[-1]) > 1:
                    raise ParseError("unreadable")
                continue
            if plain:
                self._step = None
                self._append(_value(plain))
            elif letter in _SQUEEZED:
                self._step = None
                self._append(_value(_SQUEEZED[letter] + digits))
            elif letter in _DIFFERENCE:
                if not self.values:
                    raise ParseError("unreadable")
                self._step = _value(_DIFFERENCE[letter] + digits)
                self._append(self.values[-1] + self._step)
            else:
                count = _value(_DUPLICATE[letter] + digits)
                if not self.values or count > MAX_POINTS:
                    raise ParseError("unreadable")
                # The count includes the item already stored.
                for _ in range(int(count) - 1):
                    self._append(self.values[-1] + (self._step or 0))


def parse_jcamp(data: bytes) -> Curve:
    header: dict[str, str] = {}
    ordinates = _Ordinates()
    x: list[float] = []
    y: list[float] = []
    table = ""
    for label, line in _records(decode(data)):
        if label in ("XYDATA", "XYPOINTS"):
            if line.startswith("("):
                if table:
                    break  # only the first block of a compound file
                table = "".join(line.split()).upper()
                # Some writers drop a closing bracket.
                if table.startswith("(X++(Y..Y)"):
                    table = "(X++(Y..Y))"
                elif table != "(XY..XY)":
                    raise ParseError("not_a_spectrum")
            elif table == "(X++(Y..Y))":
                ordinates.add_line(line)
            else:
                for pair in line.split(";"):
                    parts = pair.replace(",", " ").split()
                    # Several pairs may share a line without semicolons.
                    for abscissa, ordinate in zip(parts[::2], parts[1::2], strict=True):
                        x.append(_value(abscissa))
                        y.append(_value(ordinate))
                if len(x) > MAX_POINTS:
                    raise ParseError("too_many_points")
        elif table:
            if label == "END":
                break
        else:
            header[label] = line

    if not table:
        raise ParseError("not_a_spectrum")
    x_factor = _value(header.get("XFACTOR", "1"))
    y_factor = _value(header.get("YFACTOR", "1"))
    if table == "(XY..XY)":
        x = [value * x_factor for value in x]
        y = [value * y_factor for value in y]
    else:
        y = [value * y_factor for value in ordinates.values]
        first, last = _value(header.get("FIRSTX", "")), _value(header.get("LASTX", ""))
        if len(y) < 2 or ("NPOINTS" in header and _value(header["NPOINTS"]) != len(y)):
            raise ParseError("unreadable")
        step = (last - first) / (len(y) - 1)
        x = [first + i * step for i in range(len(y))]

    x_units = header.get("XUNITS", "").upper()
    y_units = header.get("YUNITS", "").upper()
    curve = Curve(x=x, y=y)
    if "MICROMETER" in x_units:
        curve.x_label, curve.x_reversed = "Wavelength (µm)", False
    if "TRANSMI" in y_units:
        curve.y_label = "Transmittance"
    elif "ABSORB" in y_units:
        curve.y_label = "Absorbance"
    return curve
