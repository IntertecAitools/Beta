"""Parse Beta's own files (catalogue performance data + selection specimens) into tidy tables."""
import re, subprocess, json, openpyxl, pandas as pd
SRC = "/home/claude/work/mail_in/rar3"

def layout_pages(pdf):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
    for p in range(1, n + 1):
        yield p, subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), pdf, "-"], capture_output=True, text=True).stdout

def parse_ceiling():
    rows = []
    num = r"\d+(?:\.\d+)?"
    for p, txt in layout_pages(f"{SRC}/Performance Data-CeilingDiffusers.pdf"):
        model = re.search(r"\b(4W[A-Z]+-4W[A-Z]+|[A-Z0-9]{3,}-[A-Z0-9]{3,})\b", txt)
        duty = "RETURN" if "RETURN" in txt.upper() and "SUPPLY" not in txt.upper() else "SUPPLY"
        vn = None; blk = {}
        for line in txt.splitlines():
            s = line.strip()
            m = re.match(r"SIZE\s+An\s+Ak\s+Vn\s+(.*)", s)
            if m:
                vn = [float(x) for x in re.findall(num, m.group(1))]; continue
            if vn is None: continue
            if s.startswith("L/S"):
                blk = {"lps": [float(x) for x in re.findall(num, s[3:])]}; continue
            if s.startswith("Pt") and "lps" in blk:
                blk["pt"] = [float(x) for x in re.findall(num, s[2:])]; continue
            m = re.match(r"(\d{3,4})\s*[xX]\s*(\d{3,4})\s+(0\.\d+)\s+(0\.\d+)", s)
            if m and "lps" in blk:
                blk.update(size=f"{m.group(1)}x{m.group(2)}", an=float(m.group(3)), ak=float(m.group(4))); continue
            if s.startswith("Th") and "size" in blk:
                blk["th"] = re.findall(r"[\d.]+-[\d.]+-[\d.]+", s); continue
            if s.startswith("NC") and "size" in blk:
                ncs = re.findall(r"<15|\d+", s[2:])
                for i, v in enumerate(vn):
                    try:
                        th = blk["th"][i].split("-")
                        rows.append(dict(source_page=p, model=(model.group(1) if model else "4WSAD-4WRAD"), duty=duty, size_mm=blk["size"],
                                         neck_area_m2=blk["an"], effective_area_m2=blk["ak"], neck_velocity_ms=v,
                                         airflow_lps=blk["lps"][i], total_pressure_pa=round(blk["pt"][i] * 9.80665, 2),
                                         throw_m_low=float(th[0]), throw_m_mid=float(th[1]), throw_m_high=float(th[2]),
                                         nc=15 if ncs[i] == "<15" else int(ncs[i]), nc_text=ncs[i]))
                    except Exception:
                        pass
                blk = {}
    return pd.DataFrame(rows)

def parse_linear():
    txt = next(layout_pages(f"{SRC}/PerformanceData-LinearGrilles.pdf"))[1]
    widths = [int(x) for x in re.findall(r"(\d+)\s*Inch", txt)]
    ans = [float(x) for x in re.findall(r"An\s*[-=]\s*([\d.]+)", txt)]
    aks = [float(x) for x in re.findall(r"Ak\s*=\s*([\d.]+)", txt)]
    data = []
    for line in txt.splitlines():
        m = re.search(r"(\d{2,3})\s+(\d{3})\s+(0\.\d{3})\s+(\d{2})\s*$", line)
        if m: data.append(tuple(m.groups()))
    rows = []; b = -1; prev = 10**9
    for cfm, vn, pt, nc in data:
        cfm, vn, pt, nc = int(cfm), int(vn), float(pt), int(nc)
        if vn < prev: b += 1
        prev = vn
        w = widths[b]
        rows.append(dict(model="SLR/SLG/RLR/RLG", spacing_mm=12, deflection_deg=0, width_in=w, width_mm=round(w * 25.4),
                         neck_area_sqft_per_ft=ans[b], effective_area_sqft_per_ft=aks[b], cfm_per_ft=cfm,
                         airflow_lps_per_m=round(cfm * 0.471947 / 0.3048, 1), neck_velocity_fpm=vn,
                         neck_velocity_ms=round(vn * 0.00508, 2), total_pressure_inwg=pt, total_pressure_pa=round(pt * 249.0889, 1), nc=nc))
    return pd.DataFrame(rows)

def nc_val(x):
    if x is None: return None
    s = str(x).strip()
    if s in ("", "-"): return None
    if s.startswith("<"): return 15
    m = re.search(r"\d+", s); return int(m.group()) if m else None

def num(x):
    try: return float(x)
    except Exception: return None

def parse_specimen3():
    wb = openpyxl.load_workbook(f"{SRC}/specimen 3.xlsx", data_only=True); out = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = next(i for i, r in enumerate(rows) if r and r[0] == "S.No")
        for r in rows[hdr + 1:]:
            if not r or r[0] is None or r[3] is None: continue
            nr = re.findall(r"\d+", str(r[11] or "")); nr_up = int(nr[-1]) if nr else None
            out.append(dict(source="Specimen 3", project_ref="SP-07", level=ws.title.strip(), line_no=r[0], fcu_ref=r[1], location=r[2],
                            consultant_type=r[3], specified_size=str(r[4]), qty=r[5], airflow_lps=num(r[6]), beta_model=r[7],
                            velocity_ms=num(r[8]), nc_text=str(r[9]) if r[9] is not None else None, nc=nc_val(r[9]),
                            pressure_drop_pa=num(r[10]), acoustic_limit=r[11], nr_upper=nr_up, basis=r[12],
                            proposed_size=(None if r[13] in (None, "-") else str(r[13])), proposed_velocity_ms=num(r[14]),
                            proposed_nc=nc_val(r[15]), proposed_pressure_drop_pa=num(r[16])))
    return pd.DataFrame(out)

def parse_specimen1():
    wb = openpyxl.load_workbook(f"{SRC}/specimen 1.xlsx", data_only=True); out = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = next(i for i, r in enumerate(rows) if r and r[0] == "Section")
        for r in rows[hdr + 1:]:
            if not r or r[2] is None or r[6] is None: continue
            out.append(dict(source="Specimen 1", project_ref="SP-05", sheet=ws.title, section=r[0], tower=r[1], line_no=r[2], apartment=r[3],
                            equipment_ref=r[4], area_served=r[5], beta_model=r[6], duty=r[7], overall_len_mm=num(r[8]),
                            neck_mm=num(r[9]), supply_len_mm=num(r[10]), return_len_mm=num(r[11]), dummy_len_mm=num(r[12]),
                            airflow_lps=num(r[13]), qty=num(r[14])))
    return pd.DataFrame(out)

def parse_specimen2():
    wb = openpyxl.load_workbook(f"{SRC}/specimen 2.xlsx", data_only=True); ws = wb.worksheets[0]; out = []
    for r in list(ws.iter_rows(values_only=True))[3:]:
        if not r or r[1] is None or r[2] is None: continue
        loc = str(r[1]).replace("\n", " ").strip()
        out.append(dict(source="Specimen 2", project_ref="SP-06", excel_ref=r[0], location=loc, consultant_type=r[2],
                        specified_size=str(r[3]), airflow_lps_each=num(r[4]), qty=num(r[5]), ral_zone=r[6]))
    return pd.DataFrame(out)

if __name__ == "__main__":
    for name, f in [("ceiling", parse_ceiling), ("linear", parse_linear), ("spec3", parse_specimen3), ("spec1", parse_specimen1), ("spec2", parse_specimen2)]:
        df = f(); print(name, df.shape); print(df.head(3).to_string()[:900])
