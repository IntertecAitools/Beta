"""Render a simple Markdown document (headings, paragraphs, lists, quotes, pipe tables, **bold**, *italic*, `code`)
to an A4 PDF with reportlab. Made for docs/DEMO_SCRIPT_PRESENTER.md; each "# " heading after the first starts a page.
Usage: python -I tools/md_to_pdf.py <in.md> <out.pdf>"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (HRFlowable, PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

# The standard PDF fonts cannot draw arrows, box lines or symbols such as the close cross. Use the system's TrueType
# fonts when they are there (Windows: Arial, Consolas, Segoe UI Symbol); otherwise fall back to the standard fonts.
FONTS = Path("C:/Windows/Fonts")


def _register(name: str, file: str) -> bool:
    try:
        pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))
        return True
    except Exception:  # noqa: BLE001 - missing font file: keep the standard font
        return False


if all(_register(n, f) for n, f in (("Body", "arial.ttf"), ("Body-Bold", "arialbd.ttf"), ("Body-Italic", "ariali.ttf"),
                                    ("Body-BoldItalic", "arialbi.ttf"))):
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body-Italic", boldItalic="Body-BoldItalic")
    SANS, SANS_B, SANS_I = "Body", "Body-Bold", "Body-Italic"
else:
    SANS, SANS_B, SANS_I = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
MONO = "Mono" if _register("Mono", "consola.ttf") else "Courier"
SYM = "Sym" if _register("Sym", "seguisym.ttf") else None
SYMBOLS = "\u2715\u2610"  # drawn with the symbol font: close cross, check box

SS = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=SS["BodyText"], fontName=SANS, fontSize=9.5, leading=12.5, alignment=TA_LEFT)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.5, leading=11)
HEADC = ParagraphStyle("headc", parent=CELL, fontName=SANS_B, textColor=colors.white)
QUOTE = ParagraphStyle("quote", parent=BODY, leftIndent=8 * mm, textColor=colors.HexColor("#1f3b57"), fontName=SANS_I)
CUE = ParagraphStyle("cue", parent=BODY, textColor=colors.HexColor("#7a8696"), fontName=SANS_I, fontSize=9)  # *(stage direction)*
CODE = ParagraphStyle("code", parent=BODY, fontName=MONO, fontSize=8, leading=10, leftIndent=3 * mm,
                      backColor=colors.HexColor("#f1f4f7"), borderPadding=(3, 3, 3, 3), spaceBefore=3, spaceAfter=5)
H = {1: ParagraphStyle("h1", parent=SS["Heading1"], fontName=SANS_B, fontSize=17, leading=21, spaceAfter=6, textColor=colors.HexColor("#1f3b57")),
     2: ParagraphStyle("h2", parent=SS["Heading2"], fontName=SANS_B, fontSize=13, leading=16, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#1f3b57")),
     3: ParagraphStyle("h3", parent=SS["Heading3"], fontName=SANS_B, fontSize=11, leading=14, spaceBefore=6, spaceAfter=3)}


def inline(t: str) -> str:
    t = html.escape(t, quote=False)
    code: list[str] = []

    def keep(m):  # code spans are literal: no bold or italic inside them
        code.append(m.group(1))
        return f"\x00{len(code) - 1}\x00"
    t = re.sub(r"`([^`]+)`", keep, t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"\x00(\d+)\x00", lambda m: f'<font face="{MONO}">{code[int(m.group(1))]}</font>', t)
    if SYM:
        t = re.sub(f"([{SYMBOLS}])", f'<font face="{SYM}">\\1</font>', t)
    return t


def cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table(rows: list[list[str]], width: float):
    head, body = rows[0], rows[1:]
    n = max(len(r) for r in rows)
    has_head = any(head)
    data = ([[Paragraph(inline(c), HEADC) for c in head + [""] * (n - len(head))]] if has_head else []) + \
           [[Paragraph(inline(c), CELL) for c in r + [""] * (n - len(r))] for r in body]
    lens = [max(len(r[i]) if i < len(r) else 0 for r in rows) + 4 for i in range(n)]
    tot = sum(lens)
    widths = [max(width * l / tot, 18 * mm) for l in lens]
    scale = width / sum(widths)
    t = Table(data, colWidths=[w * scale for w in widths], repeatRows=1 if has_head else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c4d0")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if has_head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3b57")))
    t.setStyle(TableStyle(st))
    return t


def build(src: Path, out: Path) -> None:
    lines = src.read_text(encoding="utf-8").splitlines()
    doc = SimpleDocTemplate(str(out), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=15 * mm,
                            bottomMargin=15 * mm, title=lines[0].lstrip("# ").strip(), author="Intertec Systems")
    width = A4[0] - 32 * mm
    story, i, first_h1 = [], 0, True
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```"):  # fenced code block: kept line by line, in the fixed-width font
            i += 1
            block = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            story.append(Preformatted("\n".join(block), CODE))
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                r = cells(lines[i])
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in r if c):
                    rows.append(r)
                i += 1
            story += [table(rows, width), Spacer(1, 3 * mm)]
            continue
        m = re.match(r"^(#{1,3}) (.*)", s)
        if m:
            lvl = len(m.group(1))
            if lvl == 1 and not first_h1:
                story.append(PageBreak())
            first_h1 = first_h1 and lvl != 1
            story.append(Paragraph(inline(m.group(2)), H[lvl]))
        elif s == "---":
            story.append(HRFlowable(width="100%", color=colors.HexColor("#b8c4d0"), spaceBefore=3, spaceAfter=3))
        elif s.startswith(">"):
            story.append(Paragraph(inline(s.lstrip("> ").strip()), QUOTE))
        elif re.match(r"^(- \[ \] |- |\d+\. )", s):
            m2 = re.match(r"^(- \[ \] |- |\d+\. )(.*)", s)
            mark = {"- [ ] ": "\u2610", "- ": "\u2022"}.get(m2.group(1), m2.group(1).strip())
            story.append(Paragraph(inline(m2.group(2)), ParagraphStyle(
                "li", parent=BODY, leftIndent=6 * mm, bulletIndent=1 * mm,
                bulletFontName=SYM if SYM and mark in SYMBOLS else SANS), bulletText=mark))
        elif s.startswith("*(") and s.endswith(")*"):  # a stage direction: what to click, not to be read aloud
            story.append(Paragraph(inline(s[1:-1]), CUE))
        elif s:
            story.append(Paragraph(inline(s), BODY))
        else:
            story.append(Spacer(1, 2 * mm))
        i += 1

    def footer(c, d):
        c.saveState()
        c.setFont(SANS, 7.5)
        c.setFillColor(colors.grey)
        c.drawString(16 * mm, 8 * mm, "Beta Industrial, Design-to-Quote: presenter script")
        c.drawRightString(A4[0] - 16 * mm, 8 * mm, f"Page {d.page}")
        c.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
    print(sys.argv[2])
