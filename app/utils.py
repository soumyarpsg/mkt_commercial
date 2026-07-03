"""Shared helpers — date formatting (DD-MM-YYYY everywhere), audit trail,
Excel import/export primitives."""
import io
import re
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app import db
from app.models import AuditLog

DATE_FMT = "%d-%m-%Y"


# ------------------------------------------------------------------ dates
def fmt_date(value):
    """date/datetime -> 'DD-MM-YYYY' (the only date format in the app)."""
    if value in (None, ""):
        return ""
    if isinstance(value, (date, datetime)):
        return value.strftime(DATE_FMT)
    return str(value)


def fmt_datetime(value):
    """datetime -> 'DD-MM-YYYY HH:MM'."""
    if not value:
        return ""
    return value.strftime(DATE_FMT + " %H:%M")


def parse_date(text):
    """Accept 'DD-MM-YYYY' (canonical) or 'YYYY-MM-DD' (native date inputs)."""
    if not text:
        return None
    text = str(text).strip()
    for fmt in (DATE_FMT, "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    # Excel may hand over datetimes
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def inr(value):
    """Indian-style number grouping: 1234567.5 -> 12,34,567.50"""
    if value in (None, ""):
        return "0.00"
    try:
        value = float(value)
    except (TypeError, ValueError):
        return str(value)
    neg = value < 0
    value = abs(value)
    whole, frac = divmod(round(value, 2), 1)
    s = str(int(whole))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    out = f"{s}.{int(round(frac * 100)):02d}"
    return "-" + out if neg else out


# ------------------------------------------------------------------ audit
def audit(activity_ref, action, remarks=""):
    db.session.add(AuditLog(activity_ref=activity_ref, action=action, remarks=remarks))


# ------------------------------------------------------------------ excel
BRAND_RED = "E30613"
BRAND_ORANGE = "F47B20"


def excel_response_bytes(title, headers, rows, col_widths=None):
    """Build a styled workbook and return raw bytes."""
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31] or "Sheet1"

    header_fill = PatternFill("solid", fgColor=BRAND_RED)
    header_font = Font(color="FFFFFF", bold=True, name="Calibri", size=11)
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 22
    ws.freeze_panes = "A2"

    for row in rows:
        ws.append(["" if v is None else v for v in row])

    for i, h in enumerate(headers, start=1):
        width = (col_widths or {}).get(h)
        if not width:
            longest = max([len(str(h))] + [len(str(r[i - 1])) for r in rows if r[i - 1] is not None] or [10])
            width = min(max(longest + 3, 12), 45)
        ws.column_dimensions[get_column_letter(i)].width = width

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def read_excel_rows(file_storage):
    """Yield dict rows keyed by lower-cased/underscored header names."""
    from openpyxl import load_workbook

    wb = load_workbook(file_storage, data_only=True)
    ws = wb.active
    rows = ws.iter_rows(values_only=True)
    try:
        headers = [str(h or "").strip().lower().replace(" ", "_") for h in next(rows)]
    except StopIteration:
        return
    for raw in rows:
        if raw is None or all(v in (None, "") for v in raw):
            continue
        yield {headers[i]: raw[i] for i in range(min(len(headers), len(raw)))}
