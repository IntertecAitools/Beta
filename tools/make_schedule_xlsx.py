"""Write the same HVAC outlet schedule as tools/make_schedule_pdf.py, as an Excel workbook, for the UC1B upload.
Rows come from specimen 3 of Beta's dataset (sel_selection_line.csv), one level.
Usage: python -I tools/make_schedule_xlsx.py [level] [out.xlsx]"""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_schedule_pdf import HEAD, ROOT, rows  # noqa: E402


def write(level: str, out: Path) -> int:
    wb = Workbook()
    ws = wb.active
    ws.title = f"Level {level}"
    ws.append(HEAD)
    for c in ws[1]:
        c.font = Font(bold=True)
    data = rows(level)
    for r in data:
        ws.append([float(v) if v.replace(".", "", 1).isdigit() else v for v in r])
    for col, width in zip("ABCDEFGH", (8, 8, 30, 14, 12, 6, 14, 14)):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    wb.save(out)
    return len(data)


if __name__ == "__main__":
    level = sys.argv[1] if len(sys.argv) > 1 else "5th"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "sample_inputs" / f"HVAC_schedule_level_{level}.xlsx"
    print(out, write(level, out), "lines")
