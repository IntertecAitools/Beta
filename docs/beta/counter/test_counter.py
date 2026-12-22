import csv, os, shutil, tempfile, unittest
import ezdxf
import symbol_counter as sc

D = "../Beta_Stand_In_Pack/stand_in/drawings"
L07, B01 = f"{D}/SH-EL-LT-L07.dxf", f"{D}/SH-EL-LT-B01.dxf"
KEY = list(csv.DictReader(open(f"{D}/answer_key_counts.csv")))
TOT = {r["symbol"]: int(r["building_total_both_sheets"]) for r in csv.DictReader(open(f"{D}/answer_key_building_totals.csv"))}


def check(res, drawing):
    got = {r["symbol"]: r for r in res if r["drawing_no"] == drawing}
    exp = [k for k in KEY if k["drawing_no"] == drawing]
    bad = []
    for k in exp:
        g = got.get(k["symbol"])
        want = (int(k["block_inserts_on_plan"]), int(k["duplicate_inserts"]), int(k["true_count"]), k["in_legend"] == "True")
        have = (g["plan_inserts"], g["duplicates"], g["count"], g["in_legend"]) if g else None
        if have != want: bad.append((k["symbol"], want, have))
    return bad, set(got) - {k["symbol"] for k in exp}


class T(unittest.TestCase):
    def test_answer_key(self):
        res, _, _ = sc.build_report([L07, B01])
        for dn in ("SH-EL-LT-L07", "SH-EL-LT-B01"):
            bad, extra = check(res, dn)
            self.assertEqual(bad, []); self.assertEqual(extra, set())
        tot = {}
        for r in res: tot[r["symbol"]] = tot.get(r["symbol"], 0) + r["count"]
        self.assertEqual(tot, TOT)

    def test_flags(self):
        res, _, _ = sc.build_report([L07, B01])
        f = {(r["drawing_no"][-3:], r["symbol"]): r["flag"] for r in res}
        self.assertIn("Not in legend", f[("L07", "DL-IP")])
        self.assertIn("not used", f[("L07", "BL")])
        self.assertIn("not used", f[("B01", "PD")])

    def test_legend_other_layer_moved_and_rotated(self):
        tmp = tempfile.mkdtemp()
        out = {}
        for src in (L07, B01):
            doc = ezdxf.readfile(src); msp = doc.modelspace()
            if "KEY-X" not in doc.layers: doc.layers.add("KEY-X")
            for e in msp:                       # rename legend layer and shift the legend elsewhere
                if e.dxf.layer == "E-LGND":
                    e.dxf.layer = "KEY-X"; e.translate(60000, -5000, 0)
            for i, e in enumerate(msp.query("INSERT")):  # rotate every 3rd plan symbol
                if e.dxf.layer in ("E-LIGHT", "E-CTRL", "E-EMER") and i % 3 == 0:
                    e.dxf.rotation = 90
            p = os.path.join(tmp, os.path.basename(src)); doc.saveas(p); out[src] = p
        res, _, _ = sc.build_report(list(out.values()))
        for dn in ("SH-EL-LT-L07", "SH-EL-LT-B01"):
            bad, extra = check(res, dn)
            self.assertEqual(bad, []); self.assertEqual(extra, set())
        shutil.rmtree(tmp)

    def test_no_legend_is_reported(self):
        tmp = tempfile.mkdtemp()
        doc = ezdxf.readfile(L07); msp = doc.modelspace()
        for e in list(msp):
            if e.dxftype() == "TEXT" and e.dxf.text.strip().upper() == "LEGEND": msp.delete_entity(e)
        p = os.path.join(tmp, "x.dxf"); doc.saveas(p)
        _, _, m = sc.build_report([p])
        self.assertFalse(m[0]["legend_found"])

if __name__ == "__main__": unittest.main(verbosity=2)
