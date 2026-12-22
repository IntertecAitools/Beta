"""UC2 phase 4: reconciliation with UC3 costing quantities (read-only on the UC3 side)."""
from decimal import Decimal

import duckdb
import pytest

from uc2 import reconciliation as r
from uc2 import schedule as s

SYN = s.ROOT / "examples" / "synthetic"
LABEL = "SYNTHETIC EXAMPLE - not customer-approved"
D = Decimal


@pytest.fixture(scope="module")
def synthetic():
    return s.build_schedule(s.load_config(SYN, label=LABEL))


@pytest.fixture(scope="module")
def uc3_sample():
    return r.load_uc3_quantities_csv()


def by_item(rec):
    return {x["item_code"]: x for x in rec["rows"] if x["item_code"]}


def test_uc3_sample_quantities_are_read_as_given(uc3_sample):
    assert {k: v["qty"] for k, v in uc3_sample.items()} == {
        "LC-PD360-8M": 513, "LC-HB360-10M": 159, "LC-BRT-TMP": 2, "LC-PB4G": 55, "LC-FR1G": 55,
        "LC-LCP-IP65": 57, "LC-CBL-C1219": 55}
    assert uc3_sample["LC-PD360-8M"]["source"] == "sample_quantities.csv:line 2"


def test_project_has_nothing_to_reconcile(uc3_sample):
    rec = r.reconcile(s.build_schedule(s.load_config()), uc3_sample)
    assert {x["status"] for x in rec["rows"]} == {r.UC3_ONLY}
    assert len(rec["rows"]) == 7 and rec["open_exceptions"] == 23
    assert any("No confirmed schedule rows" in n for n in rec["notes"])


def test_synthetic_against_uc3_sample(synthetic, uc3_sample):
    rec = r.reconcile(synthetic, uc3_sample)
    items = by_item(rec)
    pd = items["LC-PD360-8M"]
    assert (pd["uc2_qty"], pd["uc3_qty"], pd["difference"], pd["status"]) == (389, 513, 124, r.UC3_EXCESS)
    assert "corridor_lobby_P 294 + spare 15 = 309" in pd["uc2_source"] and "stair_C 76 + spare 4 = 80" in pd["uc2_source"]
    assert pd["uc3_source"] == "sample_quantities.csv:line 2"
    hb = items["LC-HB360-10M"]
    assert (hb["uc2_qty"], hb["uc3_qty"], hb["difference"]) == (22, 159, 137)
    assert "SYN-FM-15" in hb["uc2_source"]
    assert {k for k, v in items.items() if v["status"] == r.UC3_ONLY} == {
        "LC-BRT-TMP", "LC-PB4G", "LC-FR1G", "LC-LCP-IP65", "LC-CBL-C1219"}
    [unmapped] = [x for x in rec["rows"] if x["status"] == r.UNMAPPED]
    assert unmapped["uc2_qty"] == 39 and "unconfirmed (suggested LC-PD360-8M)" in unmapped["status_text"]
    assert rec["label"] == LABEL and rec["open_exceptions"] == 3


@pytest.mark.parametrize("uc3_pd, status, diff", [(389, r.MATCHED, 0), (400, r.UC3_EXCESS, 11),
                                                  (300, r.UC3_SHORTAGE, -89)])
def test_matched_excess_and_shortage(synthetic, uc3_pd, status, diff):
    rec = r.reconcile(synthetic, {"LC-PD360-8M": {"qty": D(uc3_pd), "source": "test"},
                                  "LC-HB360-10M": {"qty": D(22), "source": "test"}})
    items = by_item(rec)
    assert (items["LC-PD360-8M"]["status"], items["LC-PD360-8M"]["difference"]) == (status, diff)
    assert items["LC-HB360-10M"]["status"] == r.MATCHED


def test_uc2_quantity_without_uc3_line(synthetic):
    rec = r.reconcile(synthetic, {})
    assert {x["item_code"]: x["status"] for x in rec["rows"] if x["item_code"]} == {
        "LC-PD360-8M": r.UC2_ONLY, "LC-HB360-10M": r.UC2_ONLY}


def test_illustrative_figures_are_not_uc2_quantities(synthetic, uc3_sample):
    """159 and 513 appear only on the UC3 side; UC2 quantities come from the schedule alone."""
    rec = r.reconcile(synthetic, uc3_sample)
    assert all(x["uc2_qty"] not in (159, 513, 51) for x in rec["rows"])


def test_reconcile_against_a_saved_quotation(tmp_path, synthetic):
    path = tmp_path / "q.duckdb"
    con = duckdb.connect(str(path))
    con.execute("CREATE TABLE erp_quotation_line (quote_id VARCHAR, line_no INTEGER, item_code VARCHAR, "
                "qty DECIMAL(18,2))")
    con.execute("INSERT INTO erp_quotation_line VALUES ('Q-T', 1, 'LC-PD360-8M', 300), ('Q-T', 2, 'LC-PD360-8M', 89),"
                " ('Q-T', 3, 'LC-HB360-10M', 22), ('Q-X', 1, 'LC-PB4G', 5)")
    con.close()
    uc3 = r.load_uc3_quote_quantities(path, "Q-T")
    assert uc3["LC-PD360-8M"] == {"qty": 389, "source": "Q-T line 1, Q-T line 2"}
    items = by_item(r.reconcile(synthetic, uc3))
    assert items["LC-PD360-8M"]["status"] == items["LC-HB360-10M"]["status"] == r.MATCHED
    with pytest.raises(KeyError):
        r.load_uc3_quote_quantities(path, "Q-NONE")
