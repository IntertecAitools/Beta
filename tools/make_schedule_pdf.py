"""Write an HVAC outlet schedule as a PDF with a text layer, from specimen 3 of Beta's demo dataset
(sel_selection_line.csv). One table row per text line, cells separated by " | ", so the UC1B PDF import reads it back.
Usage: python -I tools/make_schedule_pdf.py [level] [out.pdf]"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "beta" / "Beta_PRISM_Demo_Dataset_1" / "data" / "selection_1b" / "sel_selection_line.csv"
HEAD = ["Ref", "Level", "Location", "Type", "Size", "Qty", "Airflow (L/s)", "Acoustic limit"]
KEYS = ["line_no", "level", "location", "consultant_type", "specified_size", "qty", "airflow_lps", "acoustic_limit"]


def rows(level: str) -> list[list[str]]:
    with open(DATA, newline="", encoding="utf-8") as f:
        return [[(r[k] or "").replace("|", "/")[:48] for k in KEYS]
                for r in csv.DictReader(f) if r["source"] == "Specimen 3" and r["level"] == level]


def pdf_bytes(level: str = "5th") -> bytes:
    data = rows(level)
    buf = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    c.setTitle(f"HVAC outlet schedule, level {level}")
    per_page = 48
    for p in range(0, len(data), per_page):
        y = h - 40
        c.setFont("Helvetica-Bold", 11)
        c.drawString(30, y, f"HVAC air outlet schedule, project SP-07, level {level}")
        y -= 22
        c.setFont("Helvetica-Bold", 7)
        c.drawString(30, y, " | ".join(HEAD))
        c.setFont("Helvetica", 7)
        for r in data[p:p + per_page]:
            y -= 11
            c.drawString(30, y, " | ".join(r))
        c.showPage()
    c.save()
    return buf.getvalue()


if __name__ == "__main__":
    level = sys.argv[1] if len(sys.argv) > 1 else "5th"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "sample_inputs" / f"HVAC_schedule_level_{level}.pdf"
    out.write_bytes(pdf_bytes(level))
    print(out, len(rows(level)), "lines")
