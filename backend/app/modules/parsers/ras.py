"""Rigaku RAS (text): rows of angle, intensity and attenuation factor."""

from io import StringIO

from app.modules.parsers.common import MAX_LINE, MAX_POINTS, Curve, ParseError, decode, number


def parse_ras(data: bytes) -> Curve:
    x: list[float] = []
    y: list[float] = []
    scans = 0
    inside = False
    label: str | None = None
    for line in StringIO(decode(data), newline=None):
        line = line.strip()
        if line.startswith("*RAS_INT_START"):
            scans += 1
            inside = True
        elif line.startswith("*RAS_INT_END"):
            inside = False
        elif line.startswith('*MEAS_SCAN_AXIS_X "') and label is None:
            label = "ω (°)" if line.split('"')[1].lower().startswith("omega") else "2θ (°)"
        elif inside and scans == 1:
            parts = line.split() if len(line) <= MAX_LINE else []
            values = [number(part) for part in parts[:3]]
            if len(values) < 2 or values[0] is None or values[1] is None:
                raise ParseError("unreadable")
            attenuation = values[2] if len(values) > 2 and values[2] is not None else 1.0
            x.append(values[0])
            y.append(values[1] * attenuation)
            if len(x) > MAX_POINTS:
                raise ParseError("too_many_points")
    # A block without its end marker is a cut-off file.
    if inside and scans == 1:
        raise ParseError("unreadable")
    return Curve(x=x, y=y, x_label=label, scans=max(scans, 1))
