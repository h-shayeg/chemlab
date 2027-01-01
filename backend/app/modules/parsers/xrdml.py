"""PANalytical / Malvern XRDML (XML)."""

from typing import Any
from xml.etree import ElementTree

from app.modules.parsers.common import MAX_POINTS, Curve, ParseError, number

MAX_ELEMENTS = 100_000


class _Builder(ElementTree.TreeBuilder):
    """Refuses DTDs (entity bombs) and absurdly large trees."""

    count = 0

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        raise ParseError("unreadable")

    def start(self, tag: Any, attrs: dict[Any, Any]) -> ElementTree.Element:
        self.count += 1
        if self.count > MAX_ELEMENTS:
            raise ParseError("too_large")
        return super().start(tag, attrs)


def _name(element: ElementTree.Element) -> str:
    return element.tag.rpartition("}")[2]


def _find(element: ElementTree.Element, name: str) -> ElementTree.Element | None:
    return next((child for child in element if _name(child) == name), None)


def _numbers(element: ElementTree.Element) -> list[float]:
    # The limit keeps a huge text node from becoming millions of strings.
    tokens = (element.text or "").split(maxsplit=MAX_POINTS)
    if len(tokens) > MAX_POINTS:
        raise ParseError("too_many_points")
    values = [value for token in tokens if (value := number(token)) is not None]
    if len(values) != len(tokens):
        raise ParseError("unreadable")
    return values


def _axis(points: ElementTree.Element, count: int) -> tuple[list[float], str]:
    axes = {p.get("axis"): p for p in points if _name(p) == "positions"}
    # 2θ, unless it stays fixed as in a rocking curve.
    for axis, label in (("2Theta", "2θ (°)"), ("Omega", "ω (°)")):
        positions = axes.get(axis)
        if positions is None:
            continue
        listed = _find(positions, "listPositions")
        if listed is not None:
            values = _numbers(listed)
            if len(values) != count:
                raise ParseError("unreadable")
            return values, label
        start, end = _find(positions, "startPosition"), _find(positions, "endPosition")
        if start is None or end is None:
            continue
        first, last = _numbers(start), _numbers(end)
        if len(first) != 1 or len(last) != 1 or count < 2:
            raise ParseError("unreadable")
        step = (last[0] - first[0]) / (count - 1)
        return [first[0] + i * step for i in range(count)], label
    raise ParseError("not_a_spectrum")


def parse_xrdml(data: bytes) -> Curve:
    parser = ElementTree.XMLParser(target=_Builder())  # noqa: S314  DTDs are refused above
    parser.feed(data)
    root = parser.close()
    scans = [element for element in root.iter() if _name(element) == "scan"]
    points = _find(scans[0], "dataPoints") if scans else None
    if points is None:
        raise ParseError("not_a_spectrum")

    corrected = _find(points, "intensities")
    raw = _find(points, "counts")
    if corrected is not None:
        y = _numbers(corrected)
    elif raw is not None:
        y = _numbers(raw)
        factors = _find(points, "beamAttenuationFactors")
        if factors is not None:
            scale = _numbers(factors)
            if len(scale) != len(y):
                raise ParseError("unreadable")
            y = [value * factor for value, factor in zip(y, scale, strict=True)]
    else:
        raise ParseError("not_a_spectrum")

    x, label = _axis(points, len(y))
    return Curve(x=x, y=y, x_label=label, scans=len(scans))
