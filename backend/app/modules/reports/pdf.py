"""Turns report data into a right-to-left PDF. No database, no network."""

import re
from collections.abc import Sequence
from html import escape
from pathlib import Path

from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration
from weasyprint.urls import URLFetcher

from app.modules.reports import document
from app.modules.reports.document import (
    PERSIAN,
    ReportData,
    ReportTooLarge,
    SampleData,
    TypeInfo,
)

# Vazirmatn is kept beside the code, so a report looks the same on every server.
FONTS = Path(__file__).parent / "fonts"

# The degree sign has no direction of its own, so in "(°C)" it would drift away from its C.
_DEGREE = re.compile(r"°(?=[A-Za-z])")

# Layout memory grows with the text; this is about 200 samples with 1000 runs.
MAX_HTML_CHARS = 500_000

_CSS = f"""
@font-face {{
  font-family: Vazirmatn; src: url("{(FONTS / "Vazirmatn-Regular.ttf").as_uri()}");
}}
@font-face {{
  font-family: Vazirmatn; font-weight: bold;
  src: url("{(FONTS / "Vazirmatn-Bold.ttf").as_uri()}");
}}
@page {{
  size: A4; margin: 18mm 16mm;
  @bottom-center {{
    content: "صفحه " counter(page, persian) " از " counter(pages, persian);
    font-family: Vazirmatn; font-size: 8pt; color: #666; direction: rtl;
  }}
}}
html {{ direction: rtl; font-family: Vazirmatn; font-size: 9.5pt; color: #111; }}
body {{ margin: 0; }}
h1 {{ font-size: 17pt; margin: 0 0 6pt; }}
h2 {{ font-size: 13pt; margin: 14pt 0 6pt; break-after: avoid; }}
h3 {{ font-size: 11pt; margin: 12pt 0 4pt; break-after: avoid; }}
p {{ margin: 0 0 6pt; break-after: avoid; }}
tr, .whole {{ break-inside: avoid; }}
div, h1, h3 {{ overflow-wrap: anywhere; }}
.ltr {{ direction: ltr; text-align: right; }}
table {{
  width: 100%; table-layout: fixed; border-collapse: collapse; margin: 0 0 8pt;
}}
th, td {{ border: 0.5pt solid #999; padding: 2.5pt 4pt; vertical-align: top; text-align: start; }}
th {{ background: #eee; }}
"""


def _lines(text: str) -> str:
    """One block per line, each with the direction of its own text."""
    blocks = []
    for line in document.clean(text).split("\n"):
        # A line with no Persian letter is laid out left to right, or its punctuation jumps.
        attribute = "" if PERSIAN.search(line) or not line else ' class="ltr"'
        content = escape(_DEGREE.sub("\u200e°", line)) or "<br>"
        blocks.append(f"<div{attribute}>{content}</div>")
    return "".join(blocks)


def _table(
    widths: Sequence[int], rows: Sequence[Sequence[str]], header: Sequence[str] | None = None
) -> str:
    """Widths are percentages; the first column is the rightmost."""
    columns = "".join(f'<col style="width:{width}%">' for width in widths)
    head = ""
    if header is not None:
        # A thead is repeated on every page the table runs onto.
        head = "<thead><tr>" + "".join(f"<th>{_lines(x)}</th>" for x in header) + "</tr></thead>"
    body = "".join("<tr>" + "".join(f"<td>{_lines(x)}</td>" for x in row) + "</tr>" for row in rows)
    return f"<table><colgroup>{columns}</colgroup>{head}<tbody>{body}</tbody></table>"


def _sample(sample: SampleData, types: dict[str, TypeInfo]) -> str:
    parts = [f"<h3>{_lines(f'{sample.code} | {sample.material_name}')}</h3>"]
    conditions = document.condition_rows(sample)
    if conditions:
        parts.append(_table((24, 76), conditions))
    if sample.notes:
        parts.append(_lines(f"یادداشت: {sample.notes}"))
    if not sample.runs:
        parts.append(_lines(document.NO_RUNS))
        # Short enough to keep on one page, so the last line is not left alone on the next.
        return f'<div class="whole">{"".join(parts)}</div>'
    parts.append("<p>آزمایش‌ها:</p>")
    rows = document.run_rows(sample, types)
    parts.append(_table((21, 16, 12, 17, 34), rows, document.RUNS_HEADER))
    return "".join(parts)


def to_html(data: ReportData) -> str:
    parts = [f"<h1>{_lines(f'گزارش: {data.title}')}</h1>", _lines(document.intro_lines(data))]
    if data.description:
        parts.append(_lines(data.description))
    if not data.samples:
        parts.append(_lines(document.NO_SAMPLES))
    else:
        parts.append("<h2>خلاصه نمونه‌ها</h2>")
        rows = document.summary_rows(data)
        parts.append(_table((22, 30, 20, 15, 13), rows, document.SUMMARY_HEADER))
        parts.append("<h2>جزئیات نمونه‌ها</h2>")
        parts.extend(_sample(sample, data.test_types) for sample in data.samples)
    title = escape(document.clean(f"گزارش {data.title}"))
    return (
        f'<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">'
        f"<title>{title}</title></head><body>{''.join(parts)}</body></html>"
    )


def render_pdf(data: ReportData) -> bytes:
    # Everything needed is on disk; a report must never fetch anything else.
    fetcher = URLFetcher(allowed_protocols=("file", "data"))
    fonts = FontConfiguration()
    stylesheet = CSS(string=_CSS, font_config=fonts, url_fetcher=fetcher)
    source = to_html(data)
    if len(source) > MAX_HTML_CHARS:
        raise ReportTooLarge()
    html = HTML(string=source, url_fetcher=fetcher)
    content: bytes = html.write_pdf(stylesheets=[stylesheet], font_config=fonts)
    return content
