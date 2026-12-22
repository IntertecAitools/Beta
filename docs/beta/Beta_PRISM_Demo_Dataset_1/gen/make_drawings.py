"""Two synthetic, deliberately complex lighting layout drawings for testing legend-based symbol counting.

Fictional project 'Saffron Heights' (PR0001 in the demo dataset). Output: DXF (AutoCAD 2018 format), a PDF render,
and an answer key with the true count of every symbol on every level, including the traps planted in each sheet:
stacked duplicate blocks, a symbol used on the plan but missing from the legend, and legend rows not used on the level.
"""
import math, random, json, os
import ezdxf
from ezdxf.enums import TextEntityAlignment
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
import pandas as pd

OUT = "/home/claude/work/prism_demo/stand_in/drawings"
os.makedirs(OUT, exist_ok=True)
R = random.Random(2026)

SYMBOLS = {  # code: (description, mounting, layer)
    "DL": ("LED downlight 12 W, 3000 K", "Recessed in false ceiling", "E-LIGHT"),
    "DL-EM": ("LED downlight 12 W with 3 h emergency battery", "Recessed in false ceiling", "E-EMER"),
    "DL-IP": ("LED downlight 10 W, IP65 (wet areas)", "Recessed in false ceiling", "E-LIGHT"),
    "LP": ("Linear LED profile 1200 mm, 18 W/m", "Concealed in cove", "E-LIGHT"),
    "WL": ("LED wall light 8 W, IP54", "Wall, 2.2 m AFL", "E-LIGHT"),
    "EX": ("Exit sign, LED, maintained, 3 h", "Ceiling or wall above door", "E-EMER"),
    "MS": ("Motion sensor, ceiling PIR 360 deg", "Ceiling", "E-CTRL"),
    "PD": ("KNX presence detector 360 deg, 8 m", "Ceiling", "E-CTRL"),
    "HB": ("KNX high-bay presence detector, 10 m", "Soffit, up to 6 m", "E-CTRL"),
    "LC": ("Lighting control module (KNX switch actuator)", "Above false ceiling", "E-CTRL"),
    "KP": ("KNX keypad, 4 buttons", "Wall, 1.2 m AFL", "E-CTRL"),
    "SW1": ("Light switch, 1 gang", "Wall, 1.2 m AFL", "E-CTRL"),
    "SW2": ("Light switch, 2 gang", "Wall, 1.2 m AFL", "E-CTRL"),
    "LCP": ("Lighting control panel", "Wall in electrical room", "E-CTRL"),
    "BT": ("LED batten 1200 mm, 36 W, IP65", "Surface on soffit", "E-LIGHT"),
    "BT-EM": ("LED batten 1200 mm with 3 h emergency", "Surface on soffit", "E-EMER"),
    "BL": ("LED bollard 700 mm", "Ground", "E-LIGHT"),
}

def new_doc():
    doc = ezdxf.new("R2018", setup=True, units=4)  # millimetres
    for name, color in [("A-WALL", 8), ("A-DOOR", 8), ("A-ANNO", 7), ("A-GRID", 9), ("A-TTLB", 7), ("E-LIGHT", 1), ("E-EMER", 6),
                        ("E-CTRL", 5), ("E-LGND", 7), ("E-TAGS", 3)]:
        doc.layers.add(name, color=color)
    doc.styles.add("ARIALN", font="arial.ttf")
    def blk(name):
        return doc.blocks.new(name=name)
    def label(b, t, h=110, dy=0):
        b.add_text(t, height=h, dxfattribs={"style": "ARIALN"}).set_placement((0, dy), align=TextEntityAlignment.MIDDLE_CENTER)
    b = blk("DL"); b.add_circle((0, 0), 150); b.add_line((-150, 0), (150, 0)); b.add_line((0, -150), (0, 150))
    b = blk("DL-EM"); b.add_circle((0, 0), 150); h = b.add_hatch(color=6); h.paths.add_polyline_path([(0, -150), (150, 0), (0, 150)], is_closed=True)
    b = blk("DL-IP"); b.add_circle((0, 0), 150); label(b, "IP", 100)
    b = blk("LP"); b.add_lwpolyline([(-600, -50), (600, -50), (600, 50), (-600, 50)], close=True); b.add_line((-600, 0), (600, 0))
    b = blk("WL"); b.add_arc((0, 0), 150, 0, 180); b.add_line((-150, 0), (150, 0))
    b = blk("EX"); b.add_lwpolyline([(-250, -120), (250, -120), (250, 120), (-250, 120)], close=True); label(b, "EX", 120)
    b = blk("MS"); b.add_circle((0, 0), 200); label(b, "MS", 120)
    b = blk("PD"); b.add_circle((0, 0), 200); b.add_circle((0, 0), 260); label(b, "P", 140)
    b = blk("HB"); b.add_circle((0, 0), 250); b.add_circle((0, 0), 320); label(b, "HB", 140)
    b = blk("LC"); b.add_lwpolyline([(-220, -220), (220, -220), (220, 220), (-220, 220)], close=True); label(b, "LC", 140)
    b = blk("KP"); b.add_lwpolyline([(-160, -110), (160, -110), (160, 110), (-160, 110)], close=True); label(b, "KP", 100)
    b = blk("SW1"); b.add_circle((0, 0), 80); b.add_line((0, 0), (200, 200))
    b = blk("SW2"); b.add_circle((0, 0), 80); b.add_line((0, 0), (200, 200)); b.add_line((60, 0), (260, 200))
    b = blk("LCP"); b.add_lwpolyline([(-450, -150), (450, -150), (450, 150), (-450, 150)], close=True); label(b, "LCP", 140)
    b = blk("BT"); b.add_lwpolyline([(-600, -75), (600, -75), (600, 75), (-600, 75)], close=True); b.add_line((-600, 0), (600, 0))
    b = blk("BT-EM"); b.add_lwpolyline([(-600, -75), (600, -75), (600, 75), (-600, 75)], close=True)
    h = b.add_hatch(color=6); h.paths.add_polyline_path([(-600, -75), (-300, -75), (-300, 75), (-600, 75)], is_closed=True)
    b = blk("BL"); b.add_circle((0, 0), 120); b.add_circle((0, 0), 40)
    return doc

class Sheet:
    def __init__(self, drawing_no, title, level):
        self.doc = new_doc(); self.msp = self.doc.modelspace()
        self.no, self.title, self.level = drawing_no, title, level
        self.placed = []          # (code, x, y, room, is_duplicate)
    def wall_rect(self, x, y, w, h, name=None, label_h=350):
        self.msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs={"layer": "A-WALL", "const_width": 0})
        if name:
            self.msp.add_text(name, height=label_h, dxfattribs={"layer": "A-ANNO", "style": "ARIALN"}).set_placement((x + w / 2, y + h - 500), align=TextEntityAlignment.MIDDLE_CENTER)
    def put(self, code, x, y, room, rot=0, tag=True, dup=False):
        lay = SYMBOLS[code][2]
        self.msp.add_blockref(code, (x, y), dxfattribs={"layer": lay, "rotation": rot})
        self.placed.append((code, round(x), round(y), room, dup))
        if tag and R.random() < 0.35 and not dup:
            self.msp.add_text(f"{self.level[:3]}-C{R.randint(1, 24)}", height=90, dxfattribs={"layer": "E-TAGS", "style": "ARIALN"}).set_placement((x + 260, y + 180))
    def duplicate(self, code, x, y, room):
        self.put(code, x, y, room, tag=False, dup=True)
    def legend(self, x0, y0, codes):
        rowh, colw = 700, [1600, 1500, 7000, 4200]
        W = sum(colw)
        self.msp.add_text("LEGEND", height=420, dxfattribs={"layer": "E-LGND", "style": "ARIALN"}).set_placement((x0, y0 + 300))
        heads = ["SYMBOL", "CODE", "DESCRIPTION", "MOUNTING"]
        rows = [heads] + [["", c, SYMBOLS[c][0], SYMBOLS[c][1]] for c in codes]
        for i, row in enumerate(rows):
            y = y0 - (i + 1) * rowh
            self.msp.add_lwpolyline([(x0, y), (x0 + W, y), (x0 + W, y + rowh), (x0, y + rowh)], close=True, dxfattribs={"layer": "E-LGND"})
            cx = x0
            for j, cell in enumerate(row):
                if j: self.msp.add_line((cx, y), (cx, y + rowh), dxfattribs={"layer": "E-LGND"})
                if cell: self.msp.add_text(cell, height=200 if i else 220, dxfattribs={"layer": "E-LGND", "style": "ARIALN"}).set_placement((cx + 120, y + rowh / 2), align=TextEntityAlignment.MIDDLE_LEFT)
                cx += colw[j]
            if i:  # the symbol itself, drawn in the legend (must NOT be counted)
                self.msp.add_blockref(row[1], (x0 + colw[0] / 2, y + rowh / 2), dxfattribs={"layer": "E-LGND"})
        return W, rowh * (len(rows))
    def title_block(self, x0, y0, w):
        h = 2600
        self.msp.add_lwpolyline([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)], close=True, dxfattribs={"layer": "A-TTLB"})
        lines = [("SAFFRON HEIGHTS (FICTIONAL PROJECT)  -  SYNTHETIC TEST DRAWING, NOT FOR CONSTRUCTION", 300),
                 (f"{self.title}", 380), (f"DRAWING No. {self.no}    LEVEL: {self.level}    SCALE 1:100 (A1)    REV 0", 260),
                 ("CONSULTANT: CONSULTANT A (FICTIONAL)    PREPARED BY INTERTEC FOR BETA INDUSTRIAL DEMO TESTING", 220)]
        for i, (t, hh) in enumerate(lines):
            self.msp.add_text(t, height=hh, dxfattribs={"layer": "A-TTLB", "style": "ARIALN"}).set_placement((x0 + 400, y0 + h - 520 - i * 560))
    def save(self, legend_codes):
        base = f"{OUT}/{self.no}"
        self.doc.saveas(base + ".dxf")
        fig = plt.figure(figsize=(33.11, 23.39))
        ax = fig.add_axes([0.01, 0.01, 0.98, 0.98])
        cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK, min_lineweight=0.12)
        Frontend(RenderContext(self.doc), MatplotlibBackend(ax), config=cfg).draw_layout(self.msp, finalize=True)
        w, h = fig.get_size_inches(); k = 33.11 / w
        fig.set_size_inches(w * k, h * k)           # A1 width, aspect of the drawing
        fig.savefig(base + ".pdf"); fig.savefig(base + "_preview.png", dpi=40); plt.close(fig)
        return base

# ------------------------------------------------------------------ Sheet 1: typical residential floor, level 07
s = Sheet("SH-EL-LT-L07", "LEVEL 07 - LIGHTING AND LIGHTING CONTROL LAYOUT (TYPICAL RESIDENTIAL FLOOR)", "LEVEL 07")
BW, BH = 64000, 30000
s.wall_rect(0, 0, BW, BH)
cy0, cy1 = 12500, 17500                     # central corridor band
s.wall_rect(0, cy0, BW, cy1 - cy0, "CORRIDOR", 400)
# corridor: downlights every 3 m, emergency every 4th, consultant motion sensors every 9 m, presence detectors near lobbies
for i, x in enumerate(range(1500, BW, 3000)):
    s.put("DL-EM" if i % 4 == 0 else "DL", x, 15000, "Corridor")
for x in range(4500, BW, 9000):
    s.put("MS", x, 14200, "Corridor")
for x in (21000, 43000):
    s.put("PD", x, 15800, "Corridor")
# core: two lift lobbies, two stairs, service rooms in a block in the middle-north
core = [("LIFT LOBBY 1", 24000, 17500, 6000, 5000), ("LIFT LOBBY 2", 34000, 17500, 6000, 5000), ("STAIR 1", 18000, 17500, 6000, 5000),
        ("STAIR 2", 40000, 17500, 6000, 5000), ("GARBAGE RM", 30000, 17500, 4000, 2500), ("ELEC RM", 30000, 20000, 4000, 2500),
        ("TELECOM RM", 46200, 17500, 5000, 2500), ("SERVICE LOBBY", 46200, 20000, 5000, 2500)]
for name, x, y, w, h in core:
    s.wall_rect(x, y, w, h, name, 260)
    cx, cyc = x + w / 2, y + h / 2
    if name.startswith("LIFT"):
        for dx in (-1500, 1500): s.put("DL", cx + dx, cyc, name)
        s.put("PD", cx, cyc - 900, name); s.put("KP", x + 400, cyc, name, rot=90)
    elif name.startswith("STAIR"):
        s.put("DL-EM", cx - 1200, cyc, name); s.put("DL-EM", cx + 1200, cyc, name); s.put("EX", cx, y + 300, name); s.put("MS", cx, cyc + 1200, name)
    elif name == "GARBAGE RM":
        s.put("DL-IP", cx, cyc, name); s.put("MS", cx + 900, cyc, name)
    elif name == "ELEC RM":
        s.put("DL", cx, cyc, name); s.put("LCP", x + 700, y + 400, name); s.put("LC", cx + 1200, cyc, name); s.put("LC", cx + 1200, cyc - 700, name)
    elif name == "TELECOM RM":
        s.put("DL", cx, cyc, name); s.put("SW1", x + 300, y + 500, name)
    else:
        s.put("DL", cx, cyc, name); s.put("PD", cx + 1000, cyc, name)
# exits at both corridor ends
s.put("EX", 600, 15000, "Corridor", rot=90); s.put("EX", BW - 600, 15000, "Corridor", rot=90)
# apartments: 5 north, 5 south, varied mixes
apt_w = BW / 5
for side, (y, h) in enumerate([(cy1, BH - cy1), (0, cy0)]):
    for k in range(5):
        x = k * apt_w
        if side == 0 and 17000 < x + apt_w / 2 < 47000:   # north middle bays taken by the core: make them studios
            ny = 22500; s.wall_rect(x, ny, apt_w, BH - ny, f"STUDIO {k+1}{'N'}", 300)
            for gx in (x + 3000, x + 6500, x + 10000):
                s.put("DL", gx, ny + 3800, "Studio")
            s.put("DL-IP", x + 1800, ny + 1500, "Studio bath"); s.put("SW2", x + 400, ny + 600, "Studio"); s.put("WL", x + apt_w / 2, BH - 250, "Balcony")
            continue
        name = f"APT {7}{side}{k+1}"
        s.wall_rect(x, y, apt_w, h, None)
        # rooms inside the apartment
        lw = apt_w * 0.45
        rooms = [("LIVING", x, y, lw, h), ("BED 1", x + lw, y, (apt_w - lw) / 2, h * 0.55), ("BED 2", x + lw + (apt_w - lw) / 2, y, (apt_w - lw) / 2, h * 0.55),
                 ("KITCHEN", x + lw, y + h * 0.55, (apt_w - lw) * 0.6, h * 0.45), ("BATH", x + lw + (apt_w - lw) * 0.6, y + h * 0.55, (apt_w - lw) * 0.4, h * 0.45)]
        for rn, rx, ry, rw, rh in rooms:
            s.wall_rect(rx, ry, rw, rh, rn, 220)
            if rn == "BATH":
                s.put("DL-IP", rx + rw / 2, ry + rh / 2, name + " bath")
                if R.random() < 0.5: s.put("DL-IP", rx + rw / 2, ry + rh / 2 - 900, name + " bath")
                s.put("SW1", rx + 200, ry + 300, name + " bath")
            else:
                nx = max(1, int(rw // 3200)); ny_ = max(1, int(rh // 3200))
                for i in range(nx):
                    for j in range(ny_):
                        s.put("DL", rx + (i + 0.5) * rw / nx, ry + (j + 0.5) * rh / ny_, name + " " + rn.lower())
                s.put("SW2" if rn == "LIVING" else "SW1", rx + 250, ry + 350, name + " " + rn.lower())
                if rn == "LIVING":
                    s.put("LP", rx + rw / 2, ry + rh - 700, name + " living"); s.put("LP", rx + rw / 2 + 1300, ry + rh - 700, name + " living")
        s.put("WL", x + apt_w / 2, (BH - 250) if side == 0 else 250, "Balcony")
        if R.random() < 0.4: s.put("KP", x + 400, y + h / 2, name + " entry", rot=90)
# traps: three stacked duplicate motion sensors and one duplicated downlight (same insertion point twice)
for code, room in [("MS", "Corridor"), ("MS", "Corridor"), ("MS", "STAIR 1")]:
    orig = next(p for p in s.placed if p[0] == code and p[3] == room and not any(q for q in s.placed if q[4] and q[1] == p[1] and q[2] == p[2]))
    s.duplicate(code, orig[1], orig[2], room)
orig = next(p for p in s.placed if p[0] == "DL" and p[3] == "Corridor"); s.duplicate("DL", orig[1], orig[2], "Corridor")
L07_LEGEND = ["DL", "DL-EM", "LP", "WL", "EX", "MS", "PD", "LC", "KP", "SW1", "SW2", "LCP", "BL"]   # DL-IP missing on purpose; BL unused
lw_, lh_ = s.legend(0, -2500, L07_LEGEND)
s.title_block(lw_ + 2000, -2500 - lh_, BW - lw_ - 2000)
base1 = s.save(L07_LEGEND); sheets = [(s, L07_LEGEND)]

# ------------------------------------------------------------------ Sheet 2: basement 01 car park
s = Sheet("SH-EL-LT-B01", "BASEMENT 01 - CAR PARK LIGHTING AND LIGHTING CONTROL LAYOUT", "BASEMENT 01")
BW, BH = 72000, 48000
s.wall_rect(0, 0, BW, BH)
for gx in range(0, BW + 1, 8000):
    s.msp.add_line((gx, -800), (gx, BH + 800), dxfattribs={"layer": "A-GRID", "linetype": "DASHDOT"})
aisles = [6500, 24000, 41500]               # drive aisle centre lines (east-west)
CORES = [(2000, 13500, 6000, 5000), (34000, 31500, 6000, 5000), (20000, 31500, 6000, 5000), (46000, 31500, 5000, 4000), (10000, 31500, 7000, 5000), (60000, 13000, 12000, 6500)]
def in_core(x, y1, y2=None):
    y2 = y1 if y2 is None else y2
    return any(cx - 200 <= x <= cx + cw + 200 and min(y1, y2) <= cy + ch and max(y1, y2) >= cy for cx, cy, cw, ch in CORES)
for ay in aisles:
    s.msp.add_lwpolyline([(0, ay - 3250), (BW, ay - 3250)], dxfattribs={"layer": "A-WALL"}); s.msp.add_lwpolyline([(0, ay + 3250), (BW, ay + 3250)], dxfattribs={"layer": "A-WALL"})
    for x in range(0, BW, 2500):           # parking bays both sides
        for sgn in (1, -1):
            y1 = ay + sgn * 3250; y2 = y1 + sgn * 5000
            if 0 < y2 < BH and not in_core(x, y1, y2): s.msp.add_line((x, y1), (x, y2), dxfattribs={"layer": "A-WALL"})
    for i, x in enumerate(range(2000, BW - 1000, 3000)):
        s.put("BT-EM" if i % 4 == 0 else "BT", x, ay, "Drive aisle")
    for x in range(5000, BW, 10000):
        s.put("HB", x, ay + 1500, "Drive aisle")
    for x in range(3500, BW, 7000):        # battens over bays, rotated
        for sgn in (1, -1):
            yb = ay + sgn * 5750
            if 1000 < yb < BH - 1000 and not in_core(x, yb - 700, yb + 700): s.put("BT", x, yb, "Parking bays", rot=90)
# ramp and cores
s.wall_rect(60000, 13000, 12000, 6500, "RAMP UP TO GF", 400)
for x in (62000, 66000, 70000): s.put("BT-EM" if x == 66000 else "BT", x, 16250, "Ramp", rot=0)
s.put("HB", 66000, 17800, "Ramp")
for name, x, y in [("STAIR A", 2000, 13500), ("STAIR B", 34000, 31500), ("LIFT LOBBY", 20000, 31500)]:
    s.wall_rect(x, y, 6000, 5000, name, 300)
    s.put("DL-EM", x + 3000, y + 2500, name); s.put("EX", x + 3000, y + 400, name); s.put("MS", x + 4500, y + 3800, name)
s.wall_rect(46000, 31500, 5000, 4000, "ELEC RM B01", 260)
s.put("LCP", 46800, 31900, "ELEC RM B01"); s.put("LC", 49500, 33500, "ELEC RM B01"); s.put("LC", 49500, 34300, "ELEC RM B01"); s.put("LC", 48500, 34300, "ELEC RM B01")
s.put("DL", 48500, 33000, "ELEC RM B01"); s.put("SW1", 46300, 34800, "ELEC RM B01")
s.wall_rect(10000, 31500, 7000, 5000, "PUMP RM", 260); s.put("BT", 13500, 34000, "PUMP RM"); s.put("SW1", 10300, 32000, "PUMP RM")
for x in (500, BW - 500): s.put("EX", x, 24000, "Drive aisle", rot=90)
# traps: two stacked battens, one stacked high-bay detector; one batten drawn on the legend layer is in the legend only
for code, room in [("BT", "Drive aisle"), ("BT", "Parking bays"), ("HB", "Drive aisle")]:
    orig = next(p for p in s.placed if p[0] == code and p[3] == room and not p[4] and not any(q for q in s.placed if q[4] and q[1] == p[1] and q[2] == p[2]))
    s.duplicate(code, orig[1], orig[2], room)
B01_LEGEND = ["BT", "BT-EM", "HB", "MS", "EX", "LCP", "LC", "DL", "DL-EM", "SW1", "PD"]   # PD listed but not used on B01
lw_, lh_ = s.legend(0, -2500, B01_LEGEND)
s.title_block(lw_ + 2000, -2500 - lh_, BW - lw_ - 2000)
base2 = s.save(B01_LEGEND); sheets.append((s, B01_LEGEND))

# ------------------------------------------------------------------ answer key
rows, traps = [], []
for sh, leg in sheets:
    df = pd.DataFrame(sh.placed, columns=["code", "x", "y", "room", "dup"])
    used = sorted(set(df.code))
    for code in sorted(set(used) | set(leg)):
        d = df[df.code == code]
        rows.append(dict(drawing_no=sh.no, level=sh.level, symbol=code, description=SYMBOLS[code][0],
                         in_legend=code in leg, block_inserts_on_plan=int(len(d)), duplicate_inserts=int(d.dup.sum()),
                         true_count=int((~d.dup).sum()) if len(d) else 0,
                         expected_flag=("Not in legend: count it and flag it" if code not in leg and len(d) else
                                        "In legend, not used on this level" if code in leg and not len(d) else
                                        f"{int(d.dup.sum())} stacked duplicate(s) to ignore" if d.dup.sum() else "")))
key = pd.DataFrame(rows)
tot = key.groupby(["symbol", "description"], as_index=False).true_count.sum().rename(columns={"true_count": "building_total_both_sheets"})
key.to_csv(f"{OUT}/answer_key_counts.csv", index=False); tot.to_csv(f"{OUT}/answer_key_building_totals.csv", index=False)
print(key.to_string()); print(tot.to_string())
print(base1, base2)
