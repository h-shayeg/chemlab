"""Instrument file parsers. The sample files here are written by hand, in each format's layout."""

import pytest

from app.modules.parsers import service as parsers
from app.modules.parsers.common import MAX_POINTS
from app.modules.parsers.xrdml import MAX_ELEMENTS

ANGLES = [10 + i * 0.5 for i in range(12)]
COUNTS = [5, 7, 6, 9, 40, 210, 38, 8, 7, 6, 5, 6]


def _read(code: str, name: str, data: bytes | str) -> parsers.Spectrum:
    parser = parsers.find(code, name)
    assert parser is not None
    return parsers.parse(parser, data.encode() if isinstance(data, str) else data)


def _fails(code: str, name: str, data: bytes | str) -> str:
    with pytest.raises(parsers.ParseError) as caught:
        _read(code, name, data)
    return caught.value.code


def _rows(template: str = "{x} {y}") -> str:
    return "\n".join(template.format(x=x, y=y) for x, y in zip(ANGLES, COUNTS, strict=True))


def _xrdml(intensities: str, prolog: str = "") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>{prolog}
<xrdMeasurements xmlns="http://www.xrdml.com/XRDMeasurement/1.5">
 <xrdMeasurement><scan><dataPoints>
  <positions axis="2Theta" unit="deg">
   <startPosition>10.0</startPosition><endPosition>15.5</endPosition>
  </positions>
  <positions axis="Omega" unit="deg">
   <startPosition>5.0</startPosition><endPosition>7.75</endPosition>
  </positions>
  {intensities}
 </dataPoints></scan></xrdMeasurement>
</xrdMeasurements>"""


def _counts(tag: str = "intensities") -> str:
    return f"<{tag}>{' '.join(map(str, COUNTS))}</{tag}>"


def _ras(rows: str) -> str:
    return (
        '*RAS_DATA_START\n*RAS_HEADER_START\n*MEAS_SCAN_AXIS_X "TwoThetaOmega"\n'
        f"*RAS_HEADER_END\n*RAS_INT_START\n{rows}\n*RAS_INT_END\n*RAS_DATA_END\n"
    )


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("a.xy", _rows()),
        ("a.XYE", _rows("{x} {y} 1.5")),
        ("a.csv", "Sample 1\n2024,3\nAngle,Intensity\n" + _rows("{x},{y}") + "\nend"),
        ("a.txt", _rows('"{x}"\t"{y}"')),
        ("a.csv", _rows("{x};{y}").replace(".", ",")),
        ("a.dat", _rows().replace(".", ",")),
        ("a.asc", _rows("{x}, {y}")),
        ("a.csv", _rows("{x},{y}").encode("utf-16")),
        ("a.xrdml", _xrdml(_counts())),
        ("a.ras", _ras(_rows("{x} {y} 1.0"))),
    ],
)
def test_xrd_formats_give_the_same_curve(name: str, data: str | bytes) -> None:
    spectrum = _read("XRD", name, data)

    assert spectrum.x == ANGLES
    assert spectrum.y == COUNTS
    assert (spectrum.x_label, spectrum.y_label) == ("2θ (°)", "Intensity (a.u.)")
    assert (spectrum.x_reversed, spectrum.points_total) == (False, 12)


def test_raw_counts_are_corrected_for_attenuation() -> None:
    factors = f"<beamAttenuationFactors>{' '.join(['2'] * 12)}</beamAttenuationFactors>"

    spectrum = _read("XRD", "a.xrdml", _xrdml(factors + _counts("counts")))

    assert spectrum.y == [2 * count for count in COUNTS]


@pytest.mark.parametrize(
    ("header", "y_label"),
    [("cm-1,%T", "Transmittance (%)"), ("cm-1,Absorbance", "Absorbance"), ("cm-1,A", None)],
)
def test_ftir_is_stored_ascending_and_drawn_reversed(header: str, y_label: str | None) -> None:
    rows = "\n".join(f"{4000 - i * 100},{i}" for i in range(12))

    spectrum = _read("FTIR", "a.csv", f"{header}\n{rows}")

    assert (spectrum.x[0], spectrum.x[-1], spectrum.y[0]) == (2900, 4000, 11)
    assert (spectrum.x_reversed, spectrum.y_label) == (True, y_label)


def _jcamp(table: str, form: str = "(X++(Y..Y))") -> str:
    return (
        "##TITLE=test\n##JCAMP-DX=4.24\n##XUNITS=1/CM\n##YUNITS=TRANSMITTANCE\n"
        "##FIRSTX=400\n##LASTX=411\n##XFACTOR=1\n##YFACTOR=0.5\n##NPOINTS=12\n"
        f"##XYDATA={form}\n{table}\n##END=\n"
    )


# The same twelve ordinates, 100 101 103 106 106 106 106 100 90 90 90 91, in each encoding.
@pytest.mark.parametrize(
    "table",
    [
        "400 100 101 103 106 106 106\n406 106 100 90 90 90 91",  # plain
        "400+100+101+103+106+106+106\n406+106+100+90+90+90+91",  # packed
        "400A00A01A03A06A06A06\n406A06A00I0I0I0I1",  # squeezed
        "400A00JKL%%%\n406A06oj0%%J",  # differences, with check values
        "400A00JKL%U\n406A06oj0%TJ",  # differences with duplicates
        "400A00A01A03A06V\n407A00I0UI1",  # squeezed with duplicates
    ],
)
def test_jcamp_encodings_decode_alike(table: str) -> None:
    spectrum = _read("FTIR", "a.jdx", _jcamp(table))

    assert spectrum.y == [v / 2 for v in (100, 101, 103, 106, 106, 106, 106, 100, 90, 90, 90, 91)]
    assert spectrum.x == list(range(400, 412))
    assert spectrum.y_label == "Transmittance"


def test_jcamp_point_list() -> None:
    table = "\n".join(f"{x}, {y}; {x + 0.25}, {y}" for x, y in zip(ANGLES, COUNTS, strict=True))

    spectrum = _read("FTIR", "a.dx", _jcamp(table, "(XY..XY)"))

    assert spectrum.points_total == 24
    assert spectrum.y[:2] == [2.5, 2.5]


def test_downsampling_keeps_every_peak_and_dip() -> None:
    values = [10.0] * 50_000
    values[12_345], values[40_000] = 999.0, -5.0

    spectrum = _read("XRD", "a.xy", "\n".join(f"{i} {v}" for i, v in enumerate(values)))

    assert len(spectrum.x) <= parsers.MAX_PREVIEW_POINTS
    assert spectrum.points_total == 50_000
    assert (spectrum.x[0], spectrum.x[-1]) == (0, 49_999)
    assert spectrum.x == sorted(spectrum.x)
    assert spectrum.y[spectrum.x.index(12_345)] == 999.0
    assert spectrum.y[spectrum.x.index(40_000)] == -5.0


_BOMB = '<!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;">]>'


@pytest.mark.parametrize(
    ("code", "name", "data", "error"),
    [
        ("XRD", "a.xy", b"PK\x03\x04\x00\x00binary", "binary"),
        ("XRD", "a.xy", "", "not_a_spectrum"),
        ("XRD", "a.xy", "just a note about the sample", "not_a_spectrum"),
        ("XRD", "a.xy", "1 2\n3 4", "not_a_spectrum"),
        # A list of intensities only, several on a line: not angle and intensity.
        ("XRD", "a.asc", "*COUNT = 4\n" + "5, 9, 2, 1\n7, 3, 8, 4\n" * 10, "not_a_spectrum"),
        # A broken row in the middle must not silently cut the curve in half.
        ("XRD", "a.xy", _rows() + "\noops\n" + _rows("{x}9 {y}"), "not_a_spectrum"),
        ("XRD", "a.xy", "1 2\n" * (MAX_POINTS + 1), "too_many_points"),
        ("XRD", "a.xy", b"1" * (parsers.MAX_BYTES + 1), "too_large"),
        ("XRD", "a.xrdml", "<xrdMeasurements><scan>", "unreadable"),
        ("XRD", "a.xrdml", "<other/>", "not_a_spectrum"),
        ("XRD", "a.xrdml", _xrdml("<intensities>&b;</intensities>", _BOMB), "unreadable"),
        ("XRD", "a.xrdml", "<a>" + "<b/>" * MAX_ELEMENTS + "</a>", "too_large"),
        ("XRD", "a.ras", _ras("10 5 1").replace("*RAS_INT_END", ""), "unreadable"),
        ("FTIR", "a.jdx", _jcamp("400A00S99999999"), "unreadable"),
        ("FTIR", "a.jdx", _jcamp("400A00JZ99999"), "unreadable"),
        ("FTIR", "a.jdx", _jcamp("400 1 2 3"), "unreadable"),
        ("FTIR", "a.jdx", _jcamp("400 ??"), "unreadable"),
        ("FTIR", "a.jdx", "##TITLE=peaks\n##PEAK TABLE=(XY..XY)\n1,2\n##END=", "not_a_spectrum"),
    ],
)
def test_bad_files_fail_cleanly(code: str, name: str, data: str | bytes, error: str) -> None:
    assert _fails(code, name, data) == error


@pytest.mark.parametrize(
    ("code", "name"),
    [("XRD", "a.raw"), ("XRD", "a.jdx"), ("FTIR", "a.spa"), ("SEM", "a.csv"), ("XRD", "csv")],
)
def test_unknown_type_or_ending_has_no_parser(code: str, name: str) -> None:
    assert parsers.find(code, name) is None
