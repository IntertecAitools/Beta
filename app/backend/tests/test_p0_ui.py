"""Part 0.6 (revised 2026-12-21): the "AED (assumed; ...)" currency note is no longer shown on any screen."""
import re

from beta_demo import config

SRC = config.REPO_ROOT / "app" / "frontend" / "src"
NOTE = "AED (assumed; currency is an open BRD question)"


def test_no_screen_shows_the_currency_note():
    hits = [p.name for p in SRC.rglob("*.tsx") if not p.name.endswith(".test.tsx")
            and ("CurrencyNote" in p.read_text(encoding="utf-8") or NOTE in p.read_text(encoding="utf-8"))]
    assert hits == []


# ---------------------------------------------------------------- Part 0.4: no claims the build cannot support

UNSUPPORTED = [
    "more accurate", "drawing to approved quotation", "from drawing to approved", "generated from drawings",
    "from the drawings to the sch", "beta's drawings", "beta's costing rules", "ready to use", "fully automated",
]
CLAIM_FILES = ["index.html", "src/App.tsx", "src/pages/Overview.tsx", "src/pages/Uc3Costing.tsx", "src/pages/Uc2.tsx",
               "src/pages/Uc1a.tsx"]


def test_no_unsupported_claims_in_the_main_texts():
    front = config.REPO_ROOT / "app" / "frontend"
    texts = {f: (front / f).read_text(encoding="utf-8").lower() for f in CLAIM_FILES}
    texts["README.md"] = (config.REPO_ROOT / "README.md").read_text(encoding="utf-8").lower()
    found = [(f, p) for f, t in texts.items() for p in UNSUPPORTED if p in t]
    assert found == []


def test_step_summaries_say_plainly_what_each_step_does(client):
    steps = {s["id"]: s["summary"] for s in client.get("/api/steps").json()}
    for s in steps.values():
        assert not any(p in s.lower() for p in UNSUPPORTED), s
    assert "stand-in" in steps["uc1a"] and "Saffron Heights" in steps["uc1a"]
    assert "not from the UC1A drawings" in steps["uc2"] and "different building" in steps["uc2"]
    assert "regression of the demo's arithmetic" in steps["uc3-costing"]
    assert "Intertec's reading of the draft approval matrix" in steps["uc3-approval"]
    assert "Intertec's selection engine" in steps["uc1b-single"]
    assert "specimen 3" in steps["uc1b-schedule"]


def test_no_screen_names_prism():
    """The platform is Beta's own: no PRISM name in any on-screen text (comments and API paths aside)."""
    hits = []
    for p in list(SRC.rglob("*.tsx")) + list(SRC.rglob("*.ts")) + [SRC.parent / "index.html"]:
        if ".test." in p.name or p.name == "present.ts":   # present.ts holds the rewording rule itself
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            code = line.strip()
            if code.startswith(("//", "/*", "*")):
                continue
            if "PRISM" in code:
                hits.append(f"{p.name}:{n}")
    assert hits == []
