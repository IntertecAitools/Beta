"""Reference selection engine for the demo, following the method Beta described:
nearest match, linear interpolation per output, linear extrapolation above the range, engineering scaling below it,
and the smallest size that meets the user's limits. Reads combined_performance_data.csv.
"""
import math, re
import pandas as pd

OUTS = ["velocity_ms", "total_pressure_pa", "throw_low_m", "throw_mid_m", "throw_high_m", "nc", "sand_efficiency_pct", "water_penetration_l_m2_h"]

def _area(size):
    m = re.findall(r"(\d+)x(\d+)", str(size))
    return max(int(w) * int(h) for w, h in m) if m else 0

class Engine:
    def __init__(self, perf: pd.DataFrame):
        self.p = perf

    def curve(self, family, size, pattern, duty):
        c = self.p[(self.p.family == family) & (self.p["size"] == size) & (self.p.deflection_or_pattern == pattern) & (self.p.duty == duty)].sort_values("airflow")
        return c.drop_duplicates("airflow")

    def at(self, c, q):
        """Outputs of one curve at airflow q, with the basis of the answer."""
        x = c.airflow.to_numpy()
        res = {}
        if q in set(x):
            r = c[c.airflow == q].iloc[0]; basis = "Tested" if r.data_status == "Tested" else r.data_status
            for o in OUTS: res[o] = r[o]
        elif x[0] < q < x[-1]:
            i = int((x < q).sum()) - 1; a, b = c.iloc[i], c.iloc[i + 1]; t = (q - a.airflow) / (b.airflow - a.airflow)
            for o in OUTS: res[o] = (a[o] + t * (b[o] - a[o])) if pd.notna(a[o]) and pd.notna(b[o]) else None
            basis = "Interpolated" + ("" if a.data_status == b.data_status == "Tested" else f" ({a.data_status})")
        elif q > x[-1]:
            a, b = c.iloc[-2], c.iloc[-1]; t = (q - b.airflow) / (b.airflow - a.airflow)
            for o in OUTS: res[o] = (b[o] + t * (b[o] - a[o])) if pd.notna(a[o]) and pd.notna(b[o]) else None
            basis = "Extrapolated" + ("" if a.data_status == b.data_status == "Tested" else f" ({b.data_status})")
        else:  # below range: engineering scaling from the lowest tested point
            a = c.iloc[0]; k = q / a.airflow
            res = {o: None for o in OUTS}
            res["velocity_ms"] = a.velocity_ms * k
            res["total_pressure_pa"] = a.total_pressure_pa * k * k
            for o in ("throw_low_m", "throw_mid_m", "throw_high_m"):
                res[o] = a[o] * k if pd.notna(a[o]) else None
            res["nc"] = max(15.0, a.nc + 50 * math.log10(k)) if pd.notna(a.nc) else None
            basis = "Estimated (scaled below range" + ("" if a.data_status == "Tested" else f", {a.data_status}") + ")"
        return {o: (round(float(v), 2) if v is not None and pd.notna(v) else None) for o, v in res.items()}, basis

    def select(self, family, pattern, airflow, duty="Supply", max_nc=None, max_velocity=None, max_pressure=None, size=None):
        f = self.p[(self.p.family == family) & (self.p.deflection_or_pattern == pattern) & (self.p.duty == duty)]
        sizes = [size] if size else sorted(f["size"].unique(), key=_area)
        last = None
        for sz in sizes:
            c = self.curve(family, sz, pattern, duty)
            if len(c) < 2: continue
            out, basis = self.at(c, airflow)
            ok = (max_nc is None or (out["nc"] or 0) <= max_nc) and (max_velocity is None or (out["velocity_ms"] or 0) <= max_velocity) \
                 and (max_pressure is None or (out["total_pressure_pa"] or 0) <= max_pressure)
            last = (sz, out, basis, ok)
            if ok or size: return dict(size=sz, meets_limits=ok, basis=basis, **out)
        if last: return dict(size=last[0], meets_limits=False, basis=last[2] + "; no size meets the limits", **last[1])
        return dict(size=None, meets_limits=False, basis="No data for this family and pattern")
