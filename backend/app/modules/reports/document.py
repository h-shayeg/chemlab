"""Report data, the rows both formats show, and the Word file. No database, no network."""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from io import BytesIO
from typing import Any
from zoneinfo import ZoneInfo

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.table import WD_TABLE_DIRECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

from app.modules.reports.jalali import persian_date, persian_number

LOCAL_TIME = ZoneInfo("Asia/Tehran")
# Word does not carry fonts inside the file, so use one that Windows and macOS ship.
FONT = "Tahoma"

SAMPLE_STATUS = {"planned": "برنامه‌ریزی‌شده", "done": "انجام‌شده", "failed": "ناموفق"}
RUN_STATUS = {
    "pending": "در انتظار",
    "valid": "معتبر",
    "failed": "ناموفق",
    "needs_rerun": "نیاز به تکرار",
}
CONDITIONS = {
    "temperature_c": "دما (°C)",
    "duration_min": "مدت (دقیقه)",
    "solvent": "حلال",
    "molar_ratio": "نسبت مولی",
    "atmosphere": "اتمسفر",
    "ph": "pH",
    "reagents": "مواد اولیه",
}

# Characters XML cannot hold; one of them in a note would stop the whole report.
_NOT_XML = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")
PERSIAN = re.compile("[\u0590-\u08ff\ufb1d-\ufefc]")
# What may follow w:bidi inside pPr and sectPr, and w:szCs inside rPr.
_AFTER_PPR_BIDI = (
    "w:adjustRightInd",
    "w:snapToGrid",
    "w:spacing",
    "w:ind",
    "w:contextualSpacing",
    "w:mirrorIndents",
    "w:suppressOverlap",
    "w:jc",
    "w:textDirection",
    "w:textAlignment",
    "w:textboxTightWrap",
    "w:outlineLvl",
    "w:divId",
    "w:cnfStyle",
    "w:rPr",
    "w:sectPr",
    "w:pPrChange",
)
_AFTER_SECT_BIDI = ("w:rtlGutter", "w:docGrid", "w:printerSettings", "w:sectPrChange")
_AFTER_SZ_CS = (
    "w:highlight",
    "w:u",
    "w:effect",
    "w:bdr",
    "w:shd",
    "w:fitText",
    "w:vertAlign",
    "w:rtl",
    "w:cs",
    "w:em",
    "w:lang",
    "w:eastAsianLayout",
    "w:specVanish",
    "w:oMath",
)


class ReportTooLarge(Exception):
    pass


@dataclass(frozen=True)
class TypeInfo:
    name_fa: str
    metadata_schema: dict[str, Any]


@dataclass(frozen=True)
class RunData:
    test_type_code: str
    run_at: datetime
    status: str
    attempt_no: int
    instrument: str | None
    operator: str | None
    notes: str | None
    metadata: dict[str, Any]


@dataclass(frozen=True)
class SampleData:
    code: str
    material_name: str
    synthesis_date: date
    status: str
    conditions: dict[str, Any]
    metadata: dict[str, Any]
    notes: str | None
    runs: list[RunData] = field(default_factory=list)


@dataclass(frozen=True)
class ReportData:
    title: str
    description: str | None
    created_on: date
    samples: list[SampleData]
    test_types: dict[str, TypeInfo]


def clean(text: str) -> str:
    return _NOT_XML.sub("", text)


def _number(value: float) -> str:
    return str(int(value)) if value.is_integer() and abs(value) < 1e15 else str(value)


def _value(value: Any) -> str:
    if isinstance(value, bool):
        return "بله" if value else "خیر"
    if isinstance(value, float):
        return _number(value)
    if isinstance(value, list):
        return "، ".join(_value(item) for item in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _is_empty(value: Any) -> bool:
    return value is None or value in ("", [], {})


def _reagent(item: Any) -> str:
    if not isinstance(item, dict):
        return _value(item)
    amount = item.get("amount")
    parts = [str(item.get("name", ""))]
    if not _is_empty(amount):
        parts.append(f"{_value(amount)} {item.get('unit') or ''}".strip())
    return ": ".join(parts)


def condition_rows(sample: SampleData) -> list[tuple[str, str]]:
    rows = []
    # Known keys first and in a fixed order: the database does not keep one.
    keys = [k for k in CONDITIONS if k in sample.conditions]
    keys += sorted(k for k in sample.conditions if k not in CONDITIONS)
    for key in keys:
        value = sample.conditions[key]
        if _is_empty(value):
            continue
        if key == "reagents" and isinstance(value, list):
            text = "\n".join(_reagent(item) for item in value)
        else:
            text = _value(value)
        rows.append((CONDITIONS.get(key, key), text))
    rows += [(k, _value(v)) for k, v in sorted(sample.metadata.items()) if not _is_empty(v)]
    return rows


def _metadata_lines(run: RunData, info: TypeInfo | None) -> str:
    properties = info.metadata_schema.get("properties", {}) if info else {}
    lines = []
    for key, value in sorted(run.metadata.items()):
        if _is_empty(value):
            continue
        title = properties.get(key, {}).get("title", key)
        # The mark keeps a title that ends in a unit from being read in the wrong order.
        lines.append(f"{title}\u200f: {_value(value)}")
    return "\n".join(lines)


def _write(paragraph: Paragraph, text: str, *, bold: bool = False) -> None:
    """One run per line, so a Latin line is not marked as right-to-left."""
    paragraph._p.get_or_add_pPr().insert_element_before(OxmlElement("w:bidi"), *_AFTER_PPR_BIDI)
    for index, line in enumerate(clean(text).split("\n")):
        if index:
            paragraph.add_run().add_break()
        run = paragraph.add_run(line)
        if bold:
            run.bold = True
            run.font.cs_bold = True
        if PERSIAN.search(line):
            run.font.rtl = True


def _paragraph(document: DocxDocument, text: str, style: str | None = None) -> None:
    _write(document.add_paragraph(style=style), text)


def _heading(document: DocxDocument, text: str, level: int) -> None:
    _write(document.add_heading(level=level), text)


def _table(
    document: DocxDocument,
    widths: Sequence[float],
    rows: Sequence[Sequence[str]],
    *,
    header: bool = True,
) -> None:
    table = document.add_table(rows=0, cols=len(widths), style="Table Grid")
    table.table_direction = WD_TABLE_DIRECTION.RTL
    table.autofit = False
    for column, width in zip(table.columns, widths, strict=True):
        column.width = Cm(width)
    for index, values in enumerate(rows):
        row = table.add_row()
        is_header = header and index == 0
        if is_header:
            # Repeated at the top of every page the table runs onto.
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for cell, width, value in zip(row.cells, widths, values, strict=True):
            cell.width = Cm(width)
            _write(cell.paragraphs[0], value, bold=is_header)


def _set_up(document: DocxDocument) -> None:
    section = document.sections[0]
    # A4 with narrow margins: 17 cm of text.
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2)
    section._sectPr.insert_element_before(OxmlElement("w:bidi"), *_AFTER_SECT_BIDI)
    for name, size in (("Normal", 10), ("Title", 18), ("Heading 1", 14), ("Heading 2", 12)):
        style = document.styles[name]
        style.font.size = Pt(size)
        properties = style.element.get_or_add_rPr()
        fonts = properties.get_or_add_rFonts()
        # A theme font would win over the named one.
        for theme in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            fonts.attrib.pop(qn(theme), None)
        for slot in ("w:ascii", "w:hAnsi", "w:cs"):
            fonts.set(qn(slot), FONT)
        # Persian letters take their size from szCs, not sz.
        size_cs = OxmlElement("w:szCs")
        size_cs.set(qn("w:val"), str(size * 2))
        for old in properties.findall(qn("w:szCs")):
            properties.remove(old)
        properties.insert_element_before(size_cs, *_AFTER_SZ_CS)


SUMMARY_HEADER: tuple[str, ...] = ("کد", "نام ماده", "تاریخ سنتز", "وضعیت", "آزمایش‌ها")
RUNS_HEADER: tuple[str, ...] = ("آزمایش", "تاریخ", "وضعیت", "دستگاه و اپراتور", "مشخصات و یادداشت")
NO_SAMPLES = "نمونه‌ای ثبت نشده است."
NO_RUNS = "آزمایشی ثبت نشده است."


def intro_lines(data: ReportData) -> str:
    runs = sum(len(sample.runs) for sample in data.samples)
    return (
        f"تاریخ گزارش: {persian_date(data.created_on)}\n"
        f"تعداد نمونه: {persian_number(len(data.samples))}، "
        f"تعداد آزمایش: {persian_number(runs)}"
    )


def summary_rows(data: ReportData) -> list[tuple[str, ...]]:
    rows: list[tuple[str, ...]] = [
        (
            sample.code,
            sample.material_name,
            persian_date(sample.synthesis_date),
            SAMPLE_STATUS.get(sample.status, sample.status),
            persian_number(len(sample.runs)),
        )
        for sample in data.samples
    ]
    return rows


def run_rows(sample: SampleData, types: dict[str, TypeInfo]) -> list[tuple[str, ...]]:
    rows: list[tuple[str, ...]] = []
    for run in sample.runs:
        info = types.get(run.test_type_code)
        name = f"{info.name_fa if info else run.test_type_code}\n{run.test_type_code}"
        if run.attempt_no > 1:
            name += f"\nتلاش {persian_number(run.attempt_no)}"
        details = _metadata_lines(run, info)
        if run.notes:
            details = f"{details}\nیادداشت: {run.notes}".lstrip("\n")
        rows.append(
            (
                name,
                persian_date(run.run_at.astimezone(LOCAL_TIME).date()),
                RUN_STATUS.get(run.status, run.status),
                "\n".join(x for x in (run.instrument, run.operator) if x),
                details,
            )
        )
    return rows


def _sample(document: DocxDocument, sample: SampleData, types: dict[str, TypeInfo]) -> None:
    _heading(document, f"{sample.code} | {sample.material_name}", 2)
    conditions = condition_rows(sample)
    if conditions:
        _table(document, (4.0, 13.0), conditions, header=False)
    if sample.notes:
        _paragraph(document, f"یادداشت: {sample.notes}")
    if not sample.runs:
        _paragraph(document, NO_RUNS)
        return

    _paragraph(document, "آزمایش‌ها:")
    _table(document, (3.6, 2.8, 2.0, 2.8, 5.8), [RUNS_HEADER, *run_rows(sample, types)])


def render_docx(data: ReportData) -> bytes:
    document = Document()
    _set_up(document)
    _write(document.add_heading(level=0), f"گزارش: {data.title}")
    _paragraph(document, intro_lines(data))
    if data.description:
        _paragraph(document, data.description)

    if not data.samples:
        _paragraph(document, NO_SAMPLES)
    else:
        _heading(document, "خلاصه نمونه‌ها", 1)
        _table(document, (3.8, 5.0, 3.4, 2.5, 2.3), [SUMMARY_HEADER, *summary_rows(data)])
        _heading(document, "جزئیات نمونه‌ها", 1)
        for sample in data.samples:
            _sample(document, sample, data.test_types)

    out = BytesIO()
    document.save(out)
    return out.getvalue()
