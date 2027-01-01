from typing import Literal

from pydantic import BaseModel

ParseErrorCode = Literal["too_large", "too_many_points", "binary", "not_a_spectrum", "unreadable"]


class Spectrum(BaseModel):
    """One curve, ready for a chart: x ascends and both lists have the same length."""

    x: list[float]
    y: list[float]
    x_label: str
    # None when the file does not say what was measured.
    y_label: str | None
    # Draw high values of x on the left, as is usual for infrared spectra.
    x_reversed: bool
    # Points in the file, before downsampling.
    points_total: int
    # Only the first scan of a file is shown.
    scans: int = 1
