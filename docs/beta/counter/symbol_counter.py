#!/usr/bin/env python3
"""Legend-based symbol counter for DXF drawing sets (Beta use case 1A, step 1).

Reads each drawing's own legend, counts block inserts per symbol, ignores legend
swatches and stacked duplicates, flags symbols that are on the plan but not in
the legend, and lists legend rows unused on a level. Exports an Excel report.
"""
import argparse, math, os, re, sys
from collections import defaultdict, Counter
import ezdxf

DUP_TOL = 0.5          # drawing units: same block at (almost) the same point = stacked duplicate
ROW_TOL = 150.0        # vertical tolerance when matching legend swatch to its code text
IGNORE_LAYER_PREFIXES = ("A-", "S-", "M-", "G-")   # architectural/structural/etc. are not symbols


def _xy(p):
    return float(p[0]), float(p[1])


def find_legend(msp):
    """Return (legend_bbox, rows). rows = [{code, description, block, pos}]."""
    anchors = [e for e in msp.query("TEXT MTEXT")
               if e.dxftype() == "TEXT" and e.dxf.text.strip().upper() == "LEGEND"]
    if not anchors:
        return None, [], None
    anchor = anchors[0]
    layer = anchor.dxf.layer
    ax, ay = _xy(anchor.dxf.insert)
    # legend extent = everything on the legend layer (title text, table lines, swatches)
    xs, ys = [], []
    for e in msp:
        if e.dxf.layer != layer:
            continue
        t = e.dxftype()
        if t in ("TEXT", "INSERT"):
            x, y = _xy(e.dxf.insert); xs.append(x); ys.append(y)
        elif t == "LINE":
            for p in (e.dxf.start, e.dxf.end):
                x, y = _xy(p); xs.append(x); ys.append(y)
        elif t == "LWPOLYLINE":
            for p in e.get_points():
                xs.append(p[0]); ys.append(p[1])
    bbox = (min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1)
    # header columns
    cols = {}
    for e in msp.query("TEXT"):
        if e.dxf.layer == layer and e.dxf.text.strip().upper() in ("SYMBOL", "CODE", "DESCRIPTION"):
            cols[e.dxf.text.strip().upper()] = _xy(e.dxf.insert)
    code_x = cols.get("CODE", (None,))[0]
    desc_x = cols.get("DESCRIPTION", (None,))[0]
    texts = [(e.dxf.text.strip(), *_xy(e.dxf.insert)) for e in msp.query("TEXT")
             if e.dxf.layer == layer and e.dxf.text.strip().upper() not in
             ("LEGEND", "SYMBOL", "CODE", "DESCRIPTION", "MOUNTING")]
    swatches = [e for e in msp.query("INSERT") if e.dxf.layer == layer]
    rows = []
    for s in swatches:
        sx, sy = _xy(s.dxf.insert)
        same_row = [(t, x) for t, x, y in texts if abs(y - sy) <= ROW_TOL]
        code = desc = None
        for t, x in sorted(same_row, key=lambda a: a[1]):
            if code_x is not None and abs(x - code_x) < 300: code = t
            elif desc_x is not None and abs(x - desc_x) < 300: desc = t
        rows.append({"code": code or s.dxf.name, "description": desc or "", "block": s.dxf.name,
                     "pos": (sx, sy)})
    return bbox, rows, layer


def title_info(msp, fallback):
    txt = " ".join(e.dxf.text for e in msp.query("TEXT"))
    m_no = re.search(r"DRAWING\s*No\.?\s*([A-Z0-9\-_]+)", txt, re.I)
    m_lv = re.search(r"LEVEL:\s*(.+?)\s{2,}", txt + "  ", re.I)
    return (m_no.group(1) if m_no else fallback), (m_lv.group(1).strip() if m_lv else fallback)


def in_bbox(p, bb):
    return bb and bb[0] <= p[0] <= bb[2] and bb[1] <= p[1] <= bb[3]


def count_drawing(path):
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    bbox, rows, leg_layer = find_legend(msp)
    drawing_no, level = title_info(msp, os.path.basename(path))
    legend = {r["code"]: r for r in rows}
    block_to_code = {r["block"]: r["code"] for r in rows}

    seen = {}
    raw = Counter(); dup = Counter(); counted = Counter()
    swatches_skipped = 0
    locations = []
    for e in msp.query("INSERT"):
        name = e.dxf.name
        if name.startswith(("_", "*")):
            continue
        pos = _xy(e.dxf.insert)
        if in_bbox(pos, bbox) or (leg_layer and e.dxf.layer == leg_layer):
            swatches_skipped += 1; continue
        if e.dxf.layer.upper().startswith(IGNORE_LAYER_PREFIXES):
            continue
        raw[name] += 1
        cx, cy = round(pos[0] / DUP_TOL), round(pos[1] / DUP_TOL)
        is_dup = any((name, cx + i, cy + j) in seen for i in (-1, 0, 1) for j in (-1, 0, 1))
        if is_dup:
            dup[name] += 1
            locations.append((drawing_no, level, name, pos[0], pos[1], e.dxf.rotation, e.dxf.layer, "duplicate - ignored"))
            continue
        seen[(name, cx, cy)] = 1
        counted[name] += 1
        locations.append((drawing_no, level, name, pos[0], pos[1], e.dxf.rotation, e.dxf.layer, "counted"))

    out = []
    for code, r in legend.items():
        b = r["block"]
        flag = "In legend, not used on this level" if counted[b] == 0 else ""
        if dup[b]: flag = f"{dup[b]} stacked duplicate(s) ignored"
        out.append(dict(drawing_no=drawing_no, level=level, symbol=code, description=r["description"],
                        in_legend=True, plan_inserts=raw[b], duplicates=dup[b], count=counted[b], flag=flag))
    for b in raw:
        if b not in block_to_code:
            out.append(dict(drawing_no=drawing_no, level=level, symbol=b, description="(not in this drawing's legend)",
                            in_legend=False, plan_inserts=raw[b], duplicates=dup[b], count=counted[b],
                            flag="Not in legend: counted and flagged" + (f"; {dup[b]} duplicate(s) ignored" if dup[b] else "")))
    meta = dict(path=path, drawing_no=drawing_no, level=level, legend_found=bbox is not None,
                legend_rows=len(rows), swatches_skipped=swatches_skipped)
    return out, locations, meta


def build_report(paths, symbols=None, out_xlsx=None):
    results, locs, metas = [], [], []
    for p in paths:
        r, l, m = count_drawing(p)
        results += r; locs += l; metas.append(m)
    if symbols:
        wanted = {s.upper() for s in symbols}
        results = [r for r in results if r["symbol"].upper() in wanted]
        locs = [l for l in locs if l[2].upper() in wanted]
    if out_xlsx:
        write_xlsx(out_xlsx, results, locs, metas)
    return results, locs, metas


def write_xlsx(path, results, locs, metas):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    hdr = PatternFill("solid", fgColor="1F3A5F"); hf = Font(bold=True, color="FFFFFF")
    warn = PatternFill("solid", fgColor="FFF2CC")

    def head(ws, cols):
        ws.append(cols)
        for c in ws[1]:
            c.fill = hdr; c.font = hf; c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.freeze_panes = "A2"

    levels = []
    for r in results:
        if (r["drawing_no"], r["level"]) not in levels: levels.append((r["drawing_no"], r["level"]))
    syms = {}
    for r in results:
        if r["symbol"] not in syms or (not syms[r["symbol"]]["in_legend"] and r["in_legend"]):
            syms[r["symbol"]] = r
    ws = wb.active; ws.title = "Building totals"
    head(ws, ["Symbol", "Description"] + [f"{lv}\n({dn})" for dn, lv in levels] + ["BUILDING TOTAL", "Flag"])
    for s in sorted(syms):
        row = [s, syms[s]["description"]]
        tot = 0; flags = []
        for dn, lv in levels:
            m = [r for r in results if r["symbol"] == s and r["drawing_no"] == dn]
            c = m[0]["count"] if m else 0
            tot += c; row.append(c)
            if m and m[0]["flag"]: flags.append(f"{lv}: {m[0]['flag']}")
            if m and not m[0]["in_legend"]: row[1] = m[0]["description"]
        n = len(row)
        row += [None, "; ".join(flags)]
        ws.append(row)
        rr = ws.max_row
        ws.cell(rr, n + 1, f"=SUM({get_column_letter(3)}{rr}:{get_column_letter(n)}{rr})")
        ws.cell(rr, n + 1).font = Font(bold=True)
        if flags:
            for c in ws[rr]: c.fill = warn
    ws.column_dimensions["A"].width = 10; ws.column_dimensions["B"].width = 46
    for i in range(3, len(levels) + 3): ws.column_dimensions[get_column_letter(i)].width = 16
    ws.column_dimensions[get_column_letter(len(levels) + 4)].width = 70

    ws2 = wb.create_sheet("Per level detail")
    head(ws2, ["Drawing", "Level", "Symbol", "Description", "In legend", "Inserts on plan", "Duplicates ignored", "Counted", "Flag"])
    for r in results:
        ws2.append([r["drawing_no"], r["level"], r["symbol"], r["description"], "Yes" if r["in_legend"] else "NO",
                    r["plan_inserts"], r["duplicates"], r["count"], r["flag"]])
        if r["flag"]:
            for c in ws2[ws2.max_row]: c.fill = warn
    for i, w in enumerate([16, 14, 9, 46, 9, 12, 12, 9, 50], 1): ws2.column_dimensions[get_column_letter(i)].width = w

    ws3 = wb.create_sheet("Locations")
    head(ws3, ["Drawing", "Level", "Symbol", "X", "Y", "Rotation", "Layer", "Status"])
    for l in locs: ws3.append(list(l))

    ws4 = wb.create_sheet("Read log")
    head(ws4, ["File", "Drawing", "Level", "Legend found", "Legend rows", "Legend swatches skipped"])
    for m in metas:
        ws4.append([os.path.basename(m["path"]), m["drawing_no"], m["level"], "Yes" if m["legend_found"] else "NO",
                    m["legend_rows"], m["swatches_skipped"]])
    wb.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dxf", nargs="+")
    ap.add_argument("-o", "--out", default="symbol_counts.xlsx")
    ap.add_argument("-s", "--symbols", nargs="*", help="only report these legend codes")
    a = ap.parse_args()
    res, _, metas = build_report(a.dxf, a.symbols, a.out)
    for m in metas:
        print(f"{m['drawing_no']} / {m['level']}: legend {'found' if m['legend_found'] else 'NOT FOUND'}, {m['legend_rows']} rows")
    for r in res:
        print(f"{r['drawing_no']:14s} {r['symbol']:6s} {r['count']:4d}  {r['flag']}")
    print("wrote", a.out)

if __name__ == "__main__":
    main()
