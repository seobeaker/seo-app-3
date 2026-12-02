"""Write the workbook tables to an .xlsx file (openpyxl), styled like the Colab notebook export."""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .analysis import workbook_tables

HEADER_FILL = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
HEADER_FONT = Font(bold=True, color="FFFFFF")
GREEN, RED, AMBER, BLACK = "1A7A3A", "C0392B", "B8860B", "000000"

WIDTHS = {
    "Keywords": [20, 15, 34, 10, 12, 24, 14, 10, 45, 11, 18, 10, 18, 20, 15],
    "FAQ Keywords": [40, 10, 18, 10, 12, 24, 14],
    "Clusters": [28, 14, 20, 12, 12, 45, 34, 80],
    "Merged Variants": [36, 36, 30, 11, 14, 10, 45, 18, 13],
}
SECTION_TITLES = {"KEYWORD STATISTICS", "DATA FRESHNESS (rank check age)", "POSITION BREAKDOWN", "ABS POSITION BREAKDOWN",
                  "SEARCH INTENT", "NEAR-DUPLICATE MERGING"}


def _summary(ws, table: dict) -> None:
    ws["A1"] = "Ranked Keywords Report"
    ws["A1"].font = Font(bold=True, size=14)
    for i, (k, v) in enumerate(table["rows"], start=3):
        ws.cell(row=i, column=1, value=k or None)
        ws.cell(row=i, column=2, value=v if v != "" else None)
        if k in SECTION_TITLES:
            ws.cell(row=i, column=1).font = Font(bold=True, size=12)
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 40


def _table(ws, table: dict) -> None:
    headers = table["headers"]
    for c, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    numeric = set(table["numeric"])
    pos_col = headers.index("Position") if "Position" in headers else None
    age_col = headers.index("Days Old") if "Days Old" in headers else None
    for r, row in enumerate(table["rows"], start=2):
        for c, value in enumerate(row):
            cell = ws.cell(row=r, column=c + 1, value=value)
            if c in numeric:
                cell.alignment = Alignment(horizontal="right")
            if c == pos_col and isinstance(value, (int, float)):
                cell.font = Font(bold=True, color=GREEN if value <= 10 else RED if value <= 20 else BLACK)
            if c == age_col and isinstance(value, (int, float)):
                cell.font = Font(bold=True, color=GREEN if value <= 30 else AMBER if value <= 90 else RED)
    widths = WIDTHS.get(table["name"])
    for c in range(1, len(headers) + 1):
        w = widths[c - 1] if widths and c - 1 < len(widths) else (34 if c == 1 else 14)
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = "A2"
    if table["rows"]:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(table['rows']) + 1}"


def build_xlsx(run: dict) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for table in workbook_tables(run):
        ws = wb.create_sheet(table["name"])
        if table["name"] == "Summary":
            _summary(ws, table)
        else:
            _table(ws, table)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def filename_for(run: dict) -> str:
    p = run["params"]
    safe = lambda s: "".join(ch if ch.isalnum() else "_" for ch in s).strip("_")  # noqa: E731
    tag = {"nonbranded": "_nonbrand", "branded": "_brand"}.get(p.get("brand_mode", "all"), "")
    stamp = (run.get("fetched_at") or "")[:16].replace("-", "").replace(":", "").replace("T", "_")
    return f"ranked_keywords_{safe(p['domain'])}_{safe(p['location_name'])}{tag}_{stamp}.xlsx"
