from datetime import UTC, date, datetime

import pytest

from app.modules.reports import pdf
from app.modules.reports.document import (
    ReportData,
    ReportTooLarge,
    RunData,
    SampleData,
    TypeInfo,
)


def _data(notes: str = "خط اول\x01") -> ReportData:
    run = RunData(
        test_type_code="FTIR",
        run_at=datetime(2026, 12, 20, 10, 0, tzinfo=UTC),
        status="valid",
        attempt_no=1,
        instrument="Bruker",
        operator=None,
        notes="Annealed at 500 °C (2 h).",
        metadata={"scans": 16},
    )
    sample = SampleData(
        code="Cu-1",
        material_name="<img src=https://example.com/x.png>",
        synthesis_date=date(2026, 12, 14),
        status="done",
        conditions={"temperature_c": 500},
        metadata={},
        notes=notes,
        runs=[run],
    )
    return ReportData(
        title="سنتز اکسید مس",
        description=None,
        created_on=date(2027, 1, 1),
        samples=[sample],
        test_types={"FTIR": TypeInfo("طیف‌سنجی فروسرخ", {})},
    )


def test_html_is_right_to_left_and_keeps_latin_lines_apart() -> None:
    html = pdf.to_html(_data())
    assert '<html lang="fa" dir="rtl">' in html
    assert '<div class="ltr">Bruker</div>' in html
    assert "<div>خط اول" not in html and "یادداشت: خط اول</div>" in html
    # The degree sign stays beside its letter inside Persian text.
    assert "دما (\u200e°C)" in html
    # What people type is text, never markup.
    assert "<img" not in html and "&lt;img" in html


def test_pdf_is_made_with_the_bundled_font() -> None:
    content = pdf.render_pdf(_data())
    assert content.startswith(b"%PDF")
    assert len(content) > 5_000


def test_a_report_too_large_for_the_worker_is_refused() -> None:
    with pytest.raises(ReportTooLarge):
        pdf.render_pdf(_data(notes="یادداشت " * 70_000))
