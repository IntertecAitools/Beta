"""Parse Beta's 'Performance Data-Grilles.pdf' (SAR, SAG, RAR, RAG) into a long table, keeping only rows that parse cleanly."""
import re, subprocess, pandas as pd
PDF = "/home/claude/work/mail_in/rar3/Performance Data-Grilles.pdf"
NUM = re.compile(r"<15|>15|\d+\.\d+|\d+-\d+(?:\.\d+)?-\d+(?:\.\d+)?|\d+\.\d+-\d+\.\d+-\d+\.\d+|\d+")

def tokens(line):
    return [(m.start(), m.group()) for m in re.finditer(r"<15|>15|\d+(?:\.\d+)?-\d+(?:\.\d+)?-\d+(?:\.\d+)?|\d+\.\d+|\d+", line)]

def parse():
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", PDF], capture_output=True, text=True).stdout).group(1))
    out = []
    for p in range(1, n + 1):
        txt = subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), PDF, "-"], capture_output=True, text=True).stdout
        if "PERFORMANCE DATA" not in txt or " Ak " not in txt and "Ak" not in txt: continue
        up = txt.upper()
        duty = "RETURN" if "PERFORMANCE DATA - RETURN" in up else "SUPPLY" if "PERFORMANCE DATA - SUPPLY" in up else None
        if not duty: continue
        lines = txt.splitlines()
        size_tok, ac = [], None
        for ln in lines:
            for m in re.finditer(r"(\d{3,4})\s*[xX]\s*(\d{3,4})", ln):
                size_tok.append((m.start() + len(m.group()) / 2, f"{m.group(1)}x{m.group(2)}"))
            s = ln.strip()
            if s.startswith("Ac") and ac is None:
                ac = [(pos, float(v)) for pos, v in tokens(ln)]
        if not ac or len(ac) < 2: continue
        groups = [{"x": x, "ac": v, "sizes": []} for x, v in ac]
        for x, sz in size_tok:
            g = min(groups, key=lambda g: abs(g["x"] - x)); g["sizes"].append(sz)
        G = len(groups)
        ak = None; cur = None; block = {}
        def flush():
            if cur is None or not block: return
            for key in ("pt", "th", "nc"):
                if key not in block or len(block[key]) != 2 * G: return
            vc = block.get("vc")
            for gi, g in enumerate(groups):
                for di, defl in enumerate((0, 45)):
                    k = 2 * gi + di
                    nc = block["nc"][k]
                    th = block["th"][k].split("-")
                    out.append(dict(source_page=p, duty=duty, size_group=" / ".join(dict.fromkeys(g["sizes"])), core_area_m2=g["ac"],
                                    effective_area_m2=(ak[k] if ak and len(ak) == 2 * G else None), deflection_deg=defl, airflow_lps=cur,
                                    core_velocity_ms=(vc[gi] if vc and len(vc) == G else None),
                                    velocity_pressure_mmwg=(block["pv"][k] if "pv" in block and len(block["pv"]) == 2 * G else None),
                                    total_pressure_mmwg=block["pt"][k], total_pressure_pa=round(block["pt"][k] * 9.80665, 2),
                                    throw_m_low=float(th[0]), throw_m_mid=float(th[1]), throw_m_high=float(th[2]),
                                    nc=15 if nc in ("<15", ">15") else int(nc), nc_text=nc))
        for ln in lines:
            s = ln.strip()
            if s.startswith("Ak") and ak is None:
                ak = [float(v) for _, v in tokens(ln)]; continue
            lead = re.match(r"^\s*(\d{2,4})(?:\s|$)", ln)
            body = s
            if lead and not s.startswith(("Ac", "Ak")):
                val = int(lead.group(1))
                if 20 <= val <= 5000 and not re.match(r"^\s*\d{2,4}\s*[xX]", ln):
                    if "Pv" in ln or "Pt" in ln or s == lead.group(1) or "Vc" in ln:
                        if cur is not None and cur != val and block.get("nc"):
                            flush(); block = {}
                        cur = val
                        body = s[len(lead.group(1)):].strip()
            for key in ("Vc", "Pv", "Pt", "Th.", "NC"):
                if body.startswith(key):
                    vals = [v for _, v in tokens(body[len(key):])]
                    k = key.rstrip(".").lower()
                    if k in ("vc", "pv", "pt"): vals = [float(v) for v in vals]
                    block[k] = vals
                    if k == "nc": flush(); block = {}
    return pd.DataFrame(out)

if __name__ == "__main__":
    df = parse()
    print(df.shape); print(df.groupby(["duty"]).size()); print(df.size_group.value_counts().head(30))
    print(df.head(12).to_string())
