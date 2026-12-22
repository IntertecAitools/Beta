"""PDF drawings made by CAD (vector lines, no scan): count symbols exactly from the drawing's own geometry.

How it works, with no OCR and no guessing of counts:
1. Every painted path on the page is read from the PDF content stream (lines, curves, rectangles).
2. The legend table is found as a grid of ruled rows; the first column holds one sample of each symbol.
3. Each sample is matched on the plan by shape and size: every part of the sample must be present at the same
   relative position. Copies stacked on the same spot are counted once and reported as duplicates.
4. Only the legend's words (codes and descriptions) are read by AI, from a sharp picture of the legend alone.
If the page is a scan, or no legend grid is found, the caller falls back to the AI reading checked by a person.
"""
from __future__ import annotations

import io
import re
import zlib  # noqa: F401  (pypdf decodes streams; kept for clarity of dependencies)
from collections import Counter, defaultdict
from pathlib import Path

from pypdf import PdfReader

_TOKEN = re.compile(rb"\s*(?:(%[^\r\n]*)|(\[)|(\])|(\((?:\\.|[^\\)])*\))|(<<|>>)|(<[0-9A-Fa-f\s]*>)|(/[^\s/\[\]()<>{}%]*)"
                    rb"|([+-]?(?:\d+\.?\d*|\.\d+))|([A-Za-z'\"*][A-Za-z0-9'\"*]*))")
POS = 0.6          # points: how close parts must sit to count as the same place
SIZE = 0.05        # 5 %: how close sizes must be


class Path_:
    __slots__ = ("subs", "stroke", "fill", "bbox", "sig", "light")

    def __init__(self, subs, stroke, fill, light=False):
        self.subs, self.stroke, self.fill, self.light = subs, stroke, fill, light   # light: a white/pale fill
        pts = [p for s in subs for p in s]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self.bbox = (min(xs), min(ys), max(xs), max(ys))
        w, h = self.bbox[2] - self.bbox[0], self.bbox[3] - self.bbox[1]
        self.sig = (len(subs), tuple(len(s) for s in subs)[:12], round(w, 1), round(h, 1))

    @property
    def w(self):
        return self.bbox[2] - self.bbox[0]

    @property
    def h(self):
        return self.bbox[3] - self.bbox[1]

    @property
    def cx(self):
        return (self.bbox[0] + self.bbox[2]) / 2

    @property
    def cy(self):
        return (self.bbox[1] + self.bbox[3]) / 2


def _mul(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2],
            a[2] * b[1] + a[3] * b[3], a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


def _bez(p0, p1, p2, p3, n=6):
    out = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                    u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def _fill_groups(subs):
    """Split a filled path into separate shapes: a subpath lying inside another one joins it (a hole)."""
    boxes = [(min(p[0] for p in s), min(p[1] for p in s), max(p[0] for p in s), max(p[1] for p in s)) for s in subs]
    groups: list[list[int]] = []
    owner = {}
    order = sorted(range(len(subs)), key=lambda i: -((boxes[i][2] - boxes[i][0]) * (boxes[i][3] - boxes[i][1])))
    for i in order:
        b = boxes[i]
        for g in groups:
            o = boxes[g[0]]
            if o[0] <= b[0] and o[1] <= b[1] and o[2] >= b[2] and o[3] >= b[3]:
                g.append(i); owner[i] = g
                break
        else:
            groups.append([i])
    return [[subs[i] for i in sorted(g)] for g in groups]


def read_paths(pdf: Path) -> tuple[list[Path_], tuple[float, float, float, float]]:
    """All painted paths of page 1 in page coordinates (y up), and the page box."""
    r = PdfReader(str(pdf))
    page = r.pages[0]
    box = tuple(float(v) for v in page.mediabox)
    contents = page.get_contents()
    data = contents.get_data() if contents is not None else b""
    ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    fill_lum = 0.0                      # 0 black .. 1 white
    stack: list = []
    nums: list[float] = []
    subs: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    out: list[Path_] = []

    def T(x, y):
        return (ctm[0] * x + ctm[2] * y + ctm[4], ctm[1] * x + ctm[3] * y + ctm[5])

    pos = 0
    n = len(data)
    while pos < n:
        m = _TOKEN.match(data, pos)
        if not m or m.end() == pos:
            pos += 1
            continue
        pos = m.end()
        if m.group(8) is not None:
            nums.append(float(m.group(8)))
            continue
        op = m.group(9)
        if op is None:
            if m.group(4) is None and m.group(7) is None:
                nums = []
            continue
        op = op.decode("latin1")
        a = nums
        nums = []
        if op == "m" and len(a) >= 2:
            if len(cur) > 1:
                subs.append(cur)
            cur = [T(a[-2], a[-1])]
        elif op == "l" and len(a) >= 2 and cur:
            cur.append(T(a[-2], a[-1]))
        elif op in ("c", "v", "y") and cur:
            p0 = cur[-1]
            if op == "c" and len(a) >= 6:
                cur.extend(_bez(p0, T(a[0], a[1]), T(a[2], a[3]), T(a[4], a[5])))
            elif op == "v" and len(a) >= 4:
                cur.extend(_bez(p0, p0, T(a[0], a[1]), T(a[2], a[3])))
            elif op == "y" and len(a) >= 4:
                q = T(a[2], a[3])
                cur.extend(_bez(p0, T(a[0], a[1]), q, q))
        elif op == "h" and cur:
            cur.append(cur[0])
        elif op == "re" and len(a) >= 4:
            if len(cur) > 1:
                subs.append(cur)
            x, y, w, h = a[-4:]
            subs.append([T(x, y), T(x + w, y), T(x + w, y + h), T(x, y + h), T(x, y)])
            cur = []
        elif op in ("S", "s", "f", "F", "f*", "B", "B*", "b", "b*", "n"):
            if len(cur) > 1:
                subs.append(cur)
            if op != "n" and subs:
                st, fi = op in ("S", "s", "B", "B*", "b", "b*"), op in ("f", "F", "f*", "B", "B*", "b", "b*")
                if fi and not st and fill_lum > 0.85:      # white background or mask: not part of the drawing
                    pass
                elif fi:      # a filled shape keeps its holes together (letters such as O, A)
                    out.extend(Path_(g, stroke=st, fill=fi) for g in _fill_groups(subs))
                else:
                    out.extend(Path_([sp], stroke=st, fill=fi) for sp in subs)
            subs, cur = [], []
        elif op == "q":
            stack.append((ctm, fill_lum))
        elif op == "Q":
            ctm, fill_lum = stack.pop() if stack else (ctm, fill_lum)
        elif op == "g" and a:
            fill_lum = a[-1]
        elif op in ("rg", "sc", "scn") and len(a) >= 3:
            fill_lum = 0.3 * a[-3] + 0.59 * a[-2] + 0.11 * a[-1]
        elif op in ("sc", "scn") and len(a) == 1:
            fill_lum = a[-1]
        elif op == "k" and len(a) >= 4:
            fill_lum = (1 - min(1, a[-4] + a[-1])) * 0.3 + (1 - min(1, a[-3] + a[-1])) * 0.59 + (1 - min(1, a[-2] + a[-1])) * 0.11
        elif op == "cm" and len(a) >= 6:
            ctm = _mul(tuple(a[-6:]), ctm)
        elif op in ("BI",):          # inline image: skip to EI
            j = data.find(b"EI", pos)
            pos = n if j < 0 else j + 2
    return out, box


def _page_border(paths: list[Path_], box) -> set[int]:
    """Paths that cover most of the page (sheet border, background)."""
    W, H = box[2] - box[0], box[3] - box[1]
    return {i for i, p in enumerate(paths) if p.w > 0.6 * W or p.h > 0.6 * H}


def find_legend_grid(paths: list[Path_]) -> dict | None:
    """The legend table: horizontal rules sharing one left and right end, evenly spaced, with vertical column rules.
    Returns the table box, the row bands (top to bottom) and the column x positions."""
    segs_h, segs_v = [], []
    for p in paths:
        if not p.stroke:
            continue
        for s in p.subs:
            for (x0, y0), (x1, y1) in zip(s, s[1:]):
                if abs(y0 - y1) < 0.05 and abs(x1 - x0) > 20:
                    segs_h.append((round(min(x0, x1), 1), round(max(x0, x1), 1), round(y0, 1)))
                elif abs(x0 - x1) < 0.05 and abs(y1 - y0) > 3:
                    segs_v.append((round(x0, 1), round(min(y0, y1), 1), round(max(y0, y1), 1)))
    groups: dict[tuple, set] = defaultdict(set)
    for x0, x1, y in segs_h:
        groups[(x0, x1)].add(y)
    best = None
    for (x0, x1), ys in groups.items():
        ys = sorted(ys, reverse=True)
        if len(ys) < 4:
            continue
        gaps = [a - b for a, b in zip(ys, ys[1:])]
        g = sorted(gaps)[len(gaps) // 2]
        if g < 4 or max(gaps) > 1.6 * g or min(gaps) < 0.6 * g:
            continue
        span = ys[0] - ys[-1]
        cov: dict[float, float] = defaultdict(float)     # how much of the table height each vertical rule covers
        for x, y0, y1 in segs_v:
            if x0 - 0.5 <= x <= x1 + 0.5:
                cov[x] += max(0.0, min(y1, ys[0]) - max(y0, ys[-1]))
        cols = sorted(x for x, c in cov.items() if c >= 0.9 * span)
        inner = [c for c in cols if x0 + 2 < c < x1 - 2]
        if not inner:
            continue
        if best is None or len(ys) > len(best["ys"]):
            best = dict(x0=x0, x1=x1, ys=ys, cols=[x0] + inner + [x1])
    if not best:
        return None
    ys = best["ys"]
    best["rows"] = [(a, b) for a, b in zip(ys, ys[1:])]     # (top, bottom), top first
    best["box"] = (best["x0"], ys[-1], best["x1"], ys[0])
    return best


def _inside(p: Path_, x0, y0, x1, y1, tol=0.3):
    return p.bbox[0] >= x0 - tol and p.bbox[1] >= y0 - tol and p.bbox[2] <= x1 + tol and p.bbox[3] <= y1 + tol


def legend_samples(paths: list[Path_], grid: dict) -> list[list[int]]:
    """Path indexes drawn inside the first column of each legend row (top to bottom). Ruling lines are excluded."""
    cx0, cx1 = grid["cols"][0], grid["cols"][1]
    out = []
    for top, bot in grid["rows"]:
        ids = [i for i, p in enumerate(paths)
               if _inside(p, cx0, bot, cx1, top) and not (p.w > 0.9 * (cx1 - cx0) or p.h > 0.9 * (top - bot))]
        out.append(ids)
    return out


ROTATIONS = (lambda dx, dy: (dx, dy), lambda dx, dy: (-dy, dx), lambda dx, dy: (-dx, -dy), lambda dx, dy: (dy, -dx))


def _key(p: Path_):
    return p.sig[:2]


def _same_size(q: Path_, w: float, h: float) -> bool:
    return abs(q.w - w) <= 0.15 + SIZE * w and abs(q.h - h) <= 0.15 + SIZE * h


def match(paths: list[Path_], sample: list[int], exclude: tuple, index=None) -> list[tuple[float, float, int]]:
    """Places on the plan where every part of the sample is drawn again at the same relative position and size,
    upright or turned by 90, 180 or 270 degrees (wall-mounted symbols are often turned). Returns (x, y, rotation)."""
    if not sample:
        return []
    parts = [paths[i] for i in sample]
    anchor = max(parts, key=lambda p: (p.w * p.h, p.w + p.h))
    by_key = index if index is not None else _index(paths)
    ex0, ey0, ex1, ey1 = exclude
    hits = []
    for rot, turn in enumerate(ROTATIONS):
        sw = (lambda p: (p.w, p.h)) if rot % 2 == 0 else (lambda p: (p.h, p.w))
        aw, ah = sw(anchor)
        rel = []
        for p in parts:
            if p is anchor:
                continue
            dx, dy = turn(p.cx - anchor.cx, p.cy - anchor.cy)
            rel.append((_key(p), *sw(p), dx, dy))
        for a in by_key.get(_key(anchor), []):
            if not _same_size(a, aw, ah) or (ex0 <= a.cx <= ex1 and ey0 <= a.cy <= ey1):
                continue
            if all(any(abs(q.cx - a.cx - dx) <= POS and abs(q.cy - a.cy - dy) <= POS and _same_size(q, w, h)
                       for q in by_key.get(k, [])) for k, w, h, dx, dy in rel):
                hits.append((a.cx, a.cy, rot))
    return hits


def _index(paths):
    by_key: dict[tuple, list[Path_]] = defaultdict(list)
    for p in paths:
        by_key[_key(p)].append(p)
    return by_key


def _places(hits):
    """One place per spot; copies stacked on the same spot (same turn) are duplicates. A round symbol matches
    in every turn at one spot: that is still one symbol."""
    spots: list[dict] = []
    for x, y, rot in hits:
        for sp in spots:
            if abs(sp["x"] - x) <= POS and abs(sp["y"] - y) <= POS:
                sp["n"][rot] = sp["n"].get(rot, 0) + 1
                break
        else:
            spots.append(dict(x=x, y=y, n={rot: 1}))
    # A symmetric symbol matches in several turns at one spot (a circle in 4, a batten in 2). Most spots hold one
    # copy, so the usual number of matches per spot is one copy; more than that at a spot are stacked copies,
    # whichever way they are turned.
    totals = [sum(sp["n"].values()) for sp in spots]
    if not totals:
        return []
    per_copy = min(Counter(totals).most_common(1)[0][0], min(totals))
    return [(sp["x"], sp["y"], max(1, round(t / per_copy))) for sp, t in zip(spots, totals)]


def find_legend(pdf: Path) -> dict | None:
    """The legend table of a vector PDF: its box and number of ruled rows (header included), or None."""
    paths, box = read_paths(pdf)
    if len(paths) < 20:
        return None
    big = _page_border(paths, box)
    grid = find_legend_grid([p for i, p in enumerate(paths) if i not in big])
    return grid and dict(box=grid["box"], rows=len(grid["rows"]))


def count(pdf: Path, legend_codes: list[str]) -> dict | None:
    """Exact counts per legend code, or None when this PDF cannot be counted from its geometry
    (no vector paths, no legend grid, or the legend rows do not line up with the codes read)."""
    paths, box = read_paths(pdf)
    if len(paths) < 20:
        return None
    big = _page_border(paths, box)
    usable = [p for i, p in enumerate(paths) if i not in big]
    grid = find_legend_grid(usable)
    if not grid:
        return None
    samples = legend_samples(usable, grid)
    rows = list(zip(grid["rows"], samples))
    if len(rows) == len(legend_codes) + 1:     # header row (SYMBOL / CODE / ...)
        rows = rows[1:]
    if len(rows) != len(legend_codes) or not legend_codes:
        return None
    idx = _index(usable)
    sigs, found = {}, {}
    for code, ((top, bot), sample) in zip(legend_codes, rows):
        found[code] = (sample, _places(match(usable, sample, grid["box"], idx)) if sample else [])
        sigs[code] = sorted(_key(usable[i]) for i in sample)
    places: list[dict] = []
    for code, (sample, spots) in found.items():
        # where a bigger symbol that contains this one stands, only the bigger one is counted
        bigger = [c for c, (s2, _) in found.items() if c != code and len(s2) > len(sample)
                  and all(sigs[code].count(k) <= sigs[c].count(k) for k in sigs[code])]
        for x, y, n in spots:
            if any(abs(x - bx) <= 3 and abs(y - by) <= 3 for c in bigger for bx, by, _ in found[c][1]):
                continue
            places.append(dict(code=code, x=x, y=y, status="counted"))
            places.extend(dict(code=code, x=x, y=y, status="duplicate") for _ in range(n - 1))
    counts = {c: sum(1 for p in places if p["code"] == c and p["status"] == "counted") for c in legend_codes}
    dups = {c: sum(1 for p in places if p["code"] == c and p["status"] == "duplicate") for c in legend_codes}
    empty = [c for c, (s, _) in found.items() if not s]
    return dict(counts=counts, duplicates=dups, places=places, legend_box=grid["box"], page=box,
                legend_rows=len(legend_codes), empty_samples=empty)


def legend_png(pdf: Path, legend_box, scale: float = 8.0) -> bytes:
    """A sharp picture of the legend alone (drawn with Pillow from the vector paths), for reading its words."""
    from PIL import Image, ImageDraw
    paths, _ = read_paths(pdf)
    x0, y0, x1, y1 = legend_box
    pad = 4
    W, H = int((x1 - x0 + 2 * pad) * scale), int((y1 - y0 + 2 * pad) * scale)
    img = Image.new("L", (W, H), 255)
    d = ImageDraw.Draw(img)

    def P(pt):
        return ((pt[0] - x0 + pad) * scale, (y1 + pad - pt[1]) * scale)

    for p in paths:
        if p.bbox[2] < x0 - pad or p.bbox[0] > x1 + pad or p.bbox[3] < y0 - pad or p.bbox[1] > y1 + pad:
            continue
        if p.fill and not p.stroke:
            outer = max(range(len(p.subs)), key=lambda i: len(p.subs[i]) and (max(q[0] for q in p.subs[i]) - min(q[0] for q in p.subs[i])) * (max(q[1] for q in p.subs[i]) - min(q[1] for q in p.subs[i])))
            for i, s in enumerate(p.subs):
                if len(s) > 2:
                    d.polygon([P(q) for q in s], fill=0 if i == outer else 255)
        else:
            for s in p.subs:
                d.line([P(q) for q in s], fill=0, width=max(1, int(scale / 3)))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def render_svg(pdf: Path, places: list[dict], wanted: list[str]) -> str:
    """The drawing as SVG with each counted symbol of the chosen codes circled (same look as the DXF view)."""
    from html import escape
    paths, box = read_paths(pdf)
    H = box[3]
    parts = []
    for p in paths:
        d = " ".join("M" + " L".join(f"{x:.1f},{H - y:.1f}" for x, y in s) for s in p.subs)
        cls = "f" if (p.fill and not p.stroke) else "s"
        parts.append(f'<path class="{cls}" d="{d}"/>' if cls == "s" else f'<path class="f" fill-rule="evenodd" d="{d} Z"/>')
    want = set(wanted)
    r = 0.006 * max(box[2], box[3])
    hits = []
    for pl in places:
        if pl["code"] not in want:
            continue
        x, y = pl["x"], H - pl["y"]
        cls = "hit counted" if pl["status"] == "counted" else "hit duplicate"
        hits.append(f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{r * (1.6 if pl["status"] == "counted" else 2.4):.1f}">'
                    f'<title>{escape(pl["code"])} ({escape(pl["status"])})</title></circle>')
        if pl["status"] == "counted":
            hits.append(f'<text class="hit-label" x="{x + r * 1.8:.1f}" y="{y - r * 1.8:.1f}" font-size="{r * 2.2:.0f}">'
                        f'{escape(pl["code"])}</text>')
    style = ("path.s{fill:none;stroke:#9aa5b1;vector-effect:non-scaling-stroke;stroke-width:0.8}"
             "path.f{fill:#9aa5b1;stroke:none}"
             ".hit.counted{fill:rgba(47,111,179,0.25);stroke:#1f5aa6;stroke-width:2}"
             ".hit.duplicate{fill:none;stroke:#c0392b;stroke-width:2;stroke-dasharray:4 3}"
             ".hit-label{fill:#1f5aa6;font-weight:600;font-family:Segoe UI,sans-serif}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box[0]:.1f} 0 {box[2] - box[0]:.1f} {H - box[1]:.1f}">'
            f"<style>{style}</style>" + "".join(parts) + "".join(hits) + "</svg>")
