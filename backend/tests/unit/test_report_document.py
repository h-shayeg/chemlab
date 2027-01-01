from datetime import UTC, date, datetime
from io import BytesIO

import pytest
from docx import Document
from docx.enum.table import WD_TABLE_DIRECTION

from app.modules.reports.document import (
    ReportData,
    RunData,
    SampleData,
    TypeInfo,
    render_docx,
)
from app.modules.reports.jalali import persian_date, to_jalali


@pytest.mark.parametrize(
    ("gregorian", "jalali"),
    [
        (date(2026, 3, 20), (1404, 12, 29)),
        (date(2026, 3, 21), (1405, 1, 1)),
        (date(2027, 1, 1), (1405, 10, 11)),
        # The last day of a leap year, and the first day of the next.
        (date(2025, 3, 20), (1403, 12, 30)),
        (date(2025, 3, 21), (1404, 1, 1)),
        (date(2026, 9, 22), (1405, 6, 31)),
        (date(2026, 9, 23), (1405, 7, 1)),
    ],
)
def test_jalali_dates(gregorian: date, jalali: tuple[int, int, int]) -> None:
    assert to_jalali(gregorian) == jalali


def test_persian_date_text() -> None:
    assert persian_date(date(2027, 1, 1)) == "۱۱ دی ۱۴۰۵"


def test_document_is_right_to_left_and_keeps_latin_text_apart() -> None:
    run = RunData(
        test_type_code="FTIR",
        # Already the next day in Tehran.
        run_at=datetime(2026, 12, 31, 21, 0, tzinfo=UTC),
        status="needs_rerun",
        attempt_no=2,
        instrument="Bruker",
        operator=None,
        # A control character, which XML cannot hold.
        notes="خط اول\x0b\x01",
        metadata={"scans": 32.0, "extra": ["a", "b"], "empty": ""},
    )
    sample = SampleData(
        code="Cu-1",
        material_name="کاتالیست مس",
        synthesis_date=date(2026, 12, 14),
        status="done",
        conditions={"ph": 7.5, "reagents": [{"name": "CuCl2", "amount": 2.0, "unit": "g"}]},
        metadata={},
        notes=None,
        runs=[run],
    )
    data = ReportData(
        title="پروژه\x00 یک",
        description=None,
        created_on=date(2027, 1, 1),
        samples=[sample],
        test_types={"FTIR": TypeInfo("فروسرخ", {"properties": {"scans": {"title": "اسکن"}}})},
    )

    document = Document(BytesIO(render_docx(data)))

    assert document.paragraphs[0].text == "گزارش: پروژه یک"
    summary, conditions, runs = document.tables
    assert all(t.table_direction == WD_TABLE_DIRECTION.RTL for t in document.tables)
    assert [c.text for c in summary.rows[1].cells] == [
        "Cu-1",
        "کاتالیست مس",
        "۲۳ آذر ۱۴۰۵",
        "انجام‌شده",
        "۱",
    ]
    assert [c.text for c in conditions.rows[1].cells] == ["مواد اولیه", "CuCl2: 2 g"]
    assert [c.text for c in runs.rows[1].cells] == [
        "فروسرخ\nFTIR\nتلاش ۲",
        "۱۱ دی ۱۴۰۵",
        "نیاز به تکرار",
        "Bruker",
        "extra\u200f: a، b\nاسکن\u200f: 32\nیادداشت: خط اول",
    ]
    code, name = summary.rows[1].cells[0], summary.rows[1].cells[1]
    assert code.paragraphs[0].runs[0].font.rtl is None
    assert name.paragraphs[0].runs[0].font.rtl is True
    assert "<w:bidi/>" in name.paragraphs[0]._p.xml
