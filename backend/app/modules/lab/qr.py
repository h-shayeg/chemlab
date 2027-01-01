"""QR images and the printable label page. Pure functions, no database."""

import html
import io
from datetime import date

import segno


def sample_link(bot_username: str, qr_token: str) -> str:
    """Opens the Mini App at this sample, from any phone camera or the in-app scanner."""
    return f"https://t.me/{bot_username}?startapp=s_{qr_token}"


def svg(link: str) -> str:
    # No fixed size, so CSS decides; a white background keeps it readable in dark mode.
    out = io.BytesIO()
    segno.make(link, error="m").save(
        out, kind="svg", border=4, omitsize=True, xmldecl=False, light="#fff"
    )
    return out.getvalue().decode()


def png(link: str) -> bytes:
    out = io.BytesIO()
    segno.make(link, error="m").save(out, kind="png", border=4, scale=10)
    return out.getvalue()


_STYLE = """
body{margin:0;padding:16px;font-family:Vazirmatn,Tahoma,sans-serif;color:#000;background:#fff}
.bar{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-bottom:16px}
.bar input{width:4em;font-size:16px;padding:6px}
.bar button{font-size:16px;padding:8px 20px}
#sheet{display:flex;flex-wrap:wrap;gap:2mm;direction:ltr}
.label{box-sizing:border-box;width:50mm;height:25mm;padding:1mm;display:flex;gap:1.5mm;
 align-items:center;overflow:hidden;border:0.2mm dashed #999;break-inside:avoid}
.label svg{width:22mm;height:22mm;flex:none}
.text{min-width:0;font-size:7pt;line-height:1.5;overflow-wrap:anywhere}
.code{font-weight:700;font-size:8pt;direction:ltr;text-align:left}
.name{max-height:3em;overflow:hidden}
@media print{body{padding:0}.bar{display:none}@page{margin:8mm}}
"""

_SCRIPT = """
var date=document.querySelector("[data-date]");
try{date.textContent=new Intl.DateTimeFormat("fa-IR-u-ca-persian",
{dateStyle:"medium",timeZone:"UTC"}).format(new Date(date.dataset.date))}catch(e){}
var sheet=document.getElementById("sheet"),first=sheet.firstElementChild;
var count=document.getElementById("count");
count.oninput=function(){
var n=Math.min(Math.max(parseInt(count.value,10)||1,1),100);
while(sheet.children.length>n)sheet.lastElementChild.remove();
while(sheet.children.length<n)sheet.appendChild(first.cloneNode(true));
};
document.getElementById("print").onclick=function(){window.print()};
"""


def _page(body: str) -> str:
    return (
        '<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>برچسب نمونه</title><style>{_STYLE}</style></head><body>{body}</body></html>"
    )


def label_page(*, code: str, material_name: str, synthesis_date: date, link: str) -> str:
    return _page(
        '<div class="bar"><label>تعداد برچسب '
        '<input id="count" type="number" min="1" max="100" value="1"></label>'
        '<button id="print" type="button">چاپ</button></div>'
        f'<div id="sheet"><div class="label">{svg(link)}<div class="text" dir="rtl">'
        f'<div class="code">{html.escape(code)}</div>'
        f'<div class="name" dir="auto">{html.escape(material_name)}</div>'
        f'<div data-date="{synthesis_date.isoformat()}">{synthesis_date.isoformat()}</div>'
        f"</div></div></div><script>{_SCRIPT}</script>"
    )


def error_page(message: str) -> str:
    return _page(f"<p>{html.escape(message)}</p>")
