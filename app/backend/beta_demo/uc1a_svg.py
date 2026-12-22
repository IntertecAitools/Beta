"""Check view of a drawing (FR-1A-08): a plain SVG of the DXF model space with every counted
symbol of the chosen codes circled, and stacked duplicates marked. Positions come from the
counter's own location output, so the view shows exactly what was counted."""
from __future__ import annotations

from html import escape

import ezdxf


def render_svg(counter, dxf_path: str, symbols: list[str]) -> str:
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    _, rows, legend_layer = counter.find_legend(msp)
    block_to_code = {r["block"]: r["code"] for r in rows}
    _, locations, _ = counter.count_drawing(dxf_path)
    wanted = set(symbols)

    xs: list[float] = []
    ys: list[float] = []
    lines: list[str] = []
    texts: list[str] = []
    others: list[str] = []

    def pt(x, y):
        xs.append(float(x)); ys.append(float(y))
        return f"{float(x):.1f},{-float(y):.1f}"

    for e in msp:
        t = e.dxftype()
        if t == "LINE":
            lines.append(f'<polyline points="{pt(e.dxf.start.x, e.dxf.start.y)} {pt(e.dxf.end.x, e.dxf.end.y)}"/>')
        elif t == "LWPOLYLINE":
            pts = [pt(p[0], p[1]) for p in e.get_points()]
            if e.closed and pts:
                pts.append(pts[0])
            lines.append(f'<polyline points="{" ".join(pts)}"/>')
        elif t == "CIRCLE":
            c = e.dxf.center
            pt(c[0], c[1])
            lines.append(f'<circle cx="{c[0]:.1f}" cy="{-c[1]:.1f}" r="{e.dxf.radius:.1f}"/>')
        elif t == "TEXT":
            x, y = e.dxf.insert[0], e.dxf.insert[1]
            pt(x, y)
            h = max(float(e.dxf.height or 100), 50)
            texts.append(f'<text x="{x:.1f}" y="{-y:.1f}" font-size="{h:.0f}">{escape(e.dxf.text)}</text>')
        elif t == "INSERT" and not e.dxf.name.startswith(("_", "*")):
            x, y = e.dxf.insert[0], e.dxf.insert[1]
            pt(x, y)
            cls = "swatch" if e.dxf.layer == legend_layer else "insert"
            others.append(f'<circle class="{cls}" cx="{x:.1f}" cy="{-y:.1f}" r="R0"/>')

    if not xs:
        return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 20"><text x="2" y="12">Empty drawing</text></svg>'
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    w, h = maxx - minx or 1, maxy - miny or 1
    pad = 0.02 * max(w, h)
    r = 0.006 * max(w, h)

    hits = []
    for (_dn, _lvl, block, x, y, _rot, _layer, status) in locations:
        code = block_to_code.get(block, block)
        if code not in wanted:
            continue
        cls = "hit counted" if status == "counted" else "hit duplicate"
        hits.append(f'<circle class="{cls}" cx="{x:.1f}" cy="{-y:.1f}" r="{r * (1.6 if status == "counted" else 2.4):.1f}">'
                    f'<title>{escape(code)} ({escape(status)})</title></circle>')
        if status == "counted":
            hits.append(f'<text class="hit-label" x="{x + r * 1.8:.1f}" y="{-y - r * 1.8:.1f}" font-size="{r * 2.2:.0f}">{escape(code)}</text>')

    vb = f"{minx - pad:.1f} {-maxy - pad:.1f} {w + 2 * pad:.1f} {h + 2 * pad:.1f}"
    style = (
        "polyline,circle{fill:none;stroke:#9aa5b1;vector-effect:non-scaling-stroke;stroke-width:0.8}"
        "text{fill:#7b8794;font-family:Segoe UI,sans-serif}"
        ".insert{fill:#cbd2d9;stroke:none}.swatch{fill:#e4e7eb;stroke:none}"
        ".hit.counted{fill:rgba(47,111,179,0.25);stroke:#1f5aa6;stroke-width:2}"
        ".hit.duplicate{fill:none;stroke:#c0392b;stroke-width:2;stroke-dasharray:4 3}"
        ".hit-label{fill:#1f5aa6;font-weight:600}"
    )
    body = "".join(lines) + "".join(texts) + "".join(o.replace('r="R0"', f'r="{r * 0.6:.1f}"') for o in others) + "".join(hits)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" preserveAspectRatio="xMidYMid meet">'
            f"<style>{style}</style><rect x=\"{minx - pad:.1f}\" y=\"{-maxy - pad:.1f}\" width=\"{w + 2 * pad:.1f}\" "
            f"height=\"{h + 2 * pad:.1f}\" fill=\"#fff\" stroke=\"none\"/>{body}</svg>")
