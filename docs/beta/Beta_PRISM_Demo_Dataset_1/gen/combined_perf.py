"""Combined performance data file (stand-in until Beta sends its compiled file).

Status of every row is explicit:
  Tested     - read from Beta's catalogue PDFs (ceiling diffusers 4WSAD, linear grilles, grilles page 2)
  Derived    - grilles and registers for sizes and airflows not on the clean page, fitted to Beta's tested points
  Stand-in   - louvers and perforated grilles, physically plausible values for the demo only; replace with Beta's data
"""
import math, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import parse_beta as pb, parse_grilles as pg

OUT = "/home/claude/work/prism_demo/stand_in"
COLS = ["family", "models_covered", "duty", "size", "deflection_or_pattern", "airflow", "airflow_unit", "core_or_neck_area_m2", "effective_area_m2",
        "free_area_pct", "velocity_ms", "velocity_basis", "total_pressure_pa", "throw_low_m", "throw_mid_m", "throw_high_m", "nc", "nc_text",
        "sand_efficiency_pct", "water_penetration_l_m2_h", "data_status", "source"]
rows = []

# 1 ceiling diffusers (tested)
cd = pb.parse_ceiling()
for r in cd.itertuples():
    rows.append(dict(family="Ceiling diffusers", models_covered="4WSAD (supply), 4WRAD (return)", duty=r.duty.title(), size=r.size_mm, deflection_or_pattern="4-way",
                     airflow=r.airflow_lps, airflow_unit="L/s per diffuser", core_or_neck_area_m2=r.neck_area_m2, effective_area_m2=r.effective_area_m2,
                     velocity_ms=r.neck_velocity_ms, velocity_basis="neck", total_pressure_pa=r.total_pressure_pa, throw_low_m=r.throw_m_low,
                     throw_mid_m=r.throw_m_mid, throw_high_m=r.throw_m_high, nc=r.nc, nc_text=r.nc_text, data_status="Tested",
                     source=f"Performance Data-CeilingDiffusers.pdf p{r.source_page}"))
# 2 linear grilles (tested)
lg = pb.parse_linear()
for r in lg.itertuples():
    rows.append(dict(family="Linear grilles", models_covered="SLR, SLG, RLR, RLG", duty="Supply", size=f"{r.width_mm} mm wide", deflection_or_pattern="0 deg, 12 mm spacing",
                     airflow=r.airflow_lps_per_m, airflow_unit="L/s per metre", core_or_neck_area_m2=round(r.neck_area_sqft_per_ft * 0.092903 / 0.3048, 4),
                     effective_area_m2=round(r.effective_area_sqft_per_ft * 0.092903 / 0.3048, 4), velocity_ms=r.neck_velocity_ms, velocity_basis="neck",
                     total_pressure_pa=r.total_pressure_pa, nc=r.nc, nc_text=str(r.nc), data_status="Tested", source="PerformanceData-LinearGrilles.pdf p1"))
# 3 grilles and registers: tested rows from the clean page, then derived rows fitted to them
g = pg.parse()
g = g[(g.source_page == 2) & (g.size_group != "")].copy()
for r in g.itertuples():
    rows.append(dict(family="Grilles and registers", models_covered="SAR, SAG, RAR, RAG (one tested curve)", duty="Supply", size=r.size_group,
                     deflection_or_pattern=f"{r.deflection_deg} deg", airflow=r.airflow_lps, airflow_unit="L/s per grille", core_or_neck_area_m2=r.core_area_m2,
                     effective_area_m2=r.effective_area_m2, velocity_ms=r.core_velocity_ms, velocity_basis="core", total_pressure_pa=r.total_pressure_pa,
                     throw_low_m=r.throw_m_low, throw_mid_m=r.throw_m_mid, throw_high_m=r.throw_m_high, nc=r.nc, nc_text=r.nc_text, data_status="Tested",
                     source="Performance Data-Grilles.pdf p2"))
fits = {}
for d in (0, 45):                     # standard scaling laws, one constant each fitted to Beta's tested points
    t = g[g.deflection_deg == d].copy()
    q = t.airflow_lps / 1000; vk = q / t.effective_area_m2
    cp = float((t.total_pressure_pa / (0.6 * vk ** 2)).median())                                  # Pt = Cp * rho/2 * Vk^2
    nn = t.nc_text.str.match(r"^\d+$")
    a = float((t.nc[nn] - 60 * np.log10(vk[nn]) - 10 * np.log10(t.effective_area_m2[nn])).median())  # NC = a + 60 log Vk + 10 log Ak
    kt = float((t.throw_m_mid * np.sqrt(t.effective_area_m2) / q).median())                       # T = Kt * Q / sqrt(Ak)
    fits[d] = dict(cp=cp, a=a, kt=kt, akr=float((t.effective_area_m2 / t.core_area_m2).median()),
                   lo=float((t.throw_m_low / t.throw_m_mid).median()), hi=float((t.throw_m_high / t.throw_m_mid).median()))
tested_sizes = set(s for grp in g.size_group for s in grp.split(" / "))
for w, h in [(200, 100), (250, 150), (400, 150), (400, 200), (600, 300), (800, 200), (800, 300), (900, 150), (1000, 300), (1000, 400), (1050, 300)]:
    sz = f"{w}x{h}"
    if sz in tested_sizes: continue
    ac = round(0.92 * w * h / 1e6, 3)
    for d in (0, 45):
        f = fits[d]; ak = round(ac * f["akr"], 3)
        for vc in (1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0):
            q = round(vc * ac * 1000)
            vk = (q / 1000) / ak
            nc = f["a"] + 60 * math.log10(vk) + 10 * math.log10(ak)
            pt = f["cp"] * 0.6 * vk ** 2
            tm = f["kt"] * (q / 1000) / math.sqrt(ak)
            rows.append(dict(family="Grilles and registers", models_covered="SAR, SAG, RAR, RAG (one tested curve)", duty="Supply", size=sz,
                             deflection_or_pattern=f"{d} deg", airflow=q, airflow_unit="L/s per grille", core_or_neck_area_m2=ac, effective_area_m2=ak,
                             velocity_ms=vc, velocity_basis="core", total_pressure_pa=round(pt, 1), throw_low_m=round(tm * f["lo"], 1),
                             throw_mid_m=round(tm, 1), throw_high_m=round(tm * f["hi"], 1), nc=max(15, round(nc)), nc_text="<15" if nc < 15 else str(round(nc)),
                             data_status="Derived", source="Derived by Intertec from the 80 tested points on p2 with standard scaling: Pt = Cp*0.6*Vk^2, NC = a + 60 log Vk + 10 log Ak, throw = Kt*Q/sqrt(Ak)"))
# 4 louvers (stand-in)
for model, kp, fa, eff0, wp_start in [("STL sand trap louver", 42.0, 33, 98.0, 1.0), ("EAL-2 exhaust air louver", 9.0, 52, None, 2.5)]:
    for v in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5):
        eff = None if eff0 is None else round(max(60.0, eff0 - 7.5 * max(0, v - 0.5) ** 1.3), 1)
        wp = 0.0 if v <= wp_start else round(4.5 * (v - wp_start) ** 2, 2)
        rows.append(dict(family="Louvers", models_covered=model.split()[0], duty="Intake" if model.startswith("STL") else "Exhaust", size="per m2 of face",
                         deflection_or_pattern=model, airflow=round(v * 1000), airflow_unit="L/s per m2 face", free_area_pct=fa, velocity_ms=v,
                         velocity_basis="face", total_pressure_pa=round(kp * v ** 2, 1), sand_efficiency_pct=eff, water_penetration_l_m2_h=wp,
                         data_status="Stand-in", source="Synthetic for the demo; replace with Beta's AMCA-certified louver data"))
# 5 perforated air grilles (stand-in)
for sz in ("300x300", "450x450", "600x300", "600x600"):
    w, h = [int(x) for x in sz.split("x")]; ak = round(0.51 * 0.9 * w * h / 1e6, 4)
    for v in (1.0, 1.5, 2.0, 2.5, 3.0, 3.5):
        q = round(v * ak * 1000)
        nc = 14 + 22 * math.log10(v) + 6 * math.log10(w * h / 90000)
        rows.append(dict(family="Perforated air grilles", models_covered="PAG (supply and return face)", duty="Supply", size=sz, deflection_or_pattern="perforated face, 51% free area",
                         airflow=q, airflow_unit="L/s per grille", core_or_neck_area_m2=round(w * h / 1e6, 3), effective_area_m2=ak, free_area_pct=51,
                         velocity_ms=v, velocity_basis="free area", total_pressure_pa=round(2.1 * v ** 2, 1), throw_low_m=round(0.6 * v, 1),
                         throw_mid_m=round(0.9 * v, 1), throw_high_m=round(1.4 * v, 1), nc=max(15, round(nc)), nc_text="<15" if nc < 15 else str(round(nc)),
                         data_status="Stand-in", source="Synthetic for the demo; replace with Beta's tested data"))
perf = pd.DataFrame(rows, columns=COLS)
perf.insert(0, "perf_id", [f"PF-{i+1:05d}" for i in range(len(perf))])

families = pd.DataFrame([
    dict(family="Grilles and registers", models="SAR, SAG, RAR, RAG; supply and return on separate sheets", inputs="Model, supply/return, size or airflow, max NC, max velocity, deflection",
         outputs="Size, core velocity, total pressure, throw (3 terminal velocities), NC", data_now="Tested (1 clean page) + derived", needed_from_beta="Full compiled table, supply and return"),
    dict(family="Linear grilles", models="SLR, SLG, RLR, RLG", inputs="Model, width, length, airflow, max NC", outputs="L/s per m, neck velocity, total pressure, NC",
         data_now="Tested (0 deg, 12 mm spacing)", needed_from_beta="Other spacings and deflections, return data"),
    dict(family="Ceiling diffusers", models="4WSAD, 4WRAD, SADB, RAD", inputs="Model, neck size, airflow, max NC, throw needed", outputs="Neck velocity, total pressure, throw, NC",
         data_now="Tested (4WSAD supply)", needed_from_beta="Return data; SADB and RAD tables"),
    dict(family="Linear slot diffusers", models="SLD45, RLD45", inputs="Slots, length, airflow, max NC", outputs="Velocity, pressure drop, throw, NC", data_now="None (specimen results only)",
         needed_from_beta="Performance table"),
    dict(family="Louvers", models="STL, EAL-2", inputs="Face size, airflow, max face velocity", outputs="Face velocity, pressure drop, sand efficiency, water penetration, free area",
         data_now="Stand-in", needed_from_beta="AMCA-certified data"),
    dict(family="Perforated air grilles", models="PAG", inputs="Size, airflow, max NC", outputs="Velocity, pressure drop, throw, NC", data_now="Stand-in", needed_from_beta="Tested data"),
    dict(family="Flow bar", models="(future)", inputs="To be defined by Beta", outputs="To be defined by Beta", data_now="None", needed_from_beta="Product and data when launched")])

method = pd.DataFrame([
    dict(step=1, rule="Nearest match", detail="Pick the tested row of the chosen model and size whose airflow is closest to the duty point; report it as Tested if equal."),
    dict(step=2, rule="Interpolation", detail="If the duty airflow lies between two tested airflows, interpolate each output separately and linearly: velocity, total pressure, each throw value, NC."),
    dict(step=3, rule="Extrapolation above the range", detail="If the duty airflow is above the highest tested airflow, extend each output linearly from the last two tested points; label Extrapolated."),
    dict(step=4, rule="Engineering scaling below the range", detail="If the airflow is below the lowest tested point or the size is not tested, scale by ratio (for example airflow per metre times length); label Estimated."),
    dict(step=5, rule="Size suggestion", detail="Try sizes from small to large and return the smallest whose NC, velocity and pressure drop meet the user's limits."),
    dict(step=6, rule="Labelling", detail="Every output carries its basis: Tested, Interpolated, Extrapolated or Estimated, so the engineer sees what is certified.")])

os.makedirs(OUT, exist_ok=True)
perf.to_csv(f"{OUT}/combined_performance_data.csv", index=False)
families.to_csv(f"{OUT}/performance_families.csv", index=False); method.to_csv(f"{OUT}/selection_method.csv", index=False)
print(perf.groupby(["family", "data_status"]).size()); print(len(perf))
print({d: {k: round(v, 3) for k, v in f.items()} for d, f in fits.items()})
