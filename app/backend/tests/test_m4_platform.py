"""M4 platform checks: no internet at runtime, local binding only, plain numbers in Excel exports."""
import io
import re
from pathlib import Path

from openpyxl import load_workbook

from conftest import as_user

REPO = Path(__file__).resolve().parents[3]
DIST = REPO / "app" / "frontend" / "dist"
URL = re.compile(r"""(?:https?:)?//[a-z0-9.-]+\.[a-z]{2,}[^\s"'`)<>]*""", re.I)

# Strings that look like URLs but are never fetched: XML namespace identifiers and React's
# error-decoder text inside the production bundle. Anything else fails the test.
NOT_FETCHED = (
    "http://www.w3.org/",
    "https://react.dev/errors/",
    "https://reactjs.org/",
    "https://react.dev/link/",
)


def external_urls(text: str) -> list[str]:
    out = []
    for m in URL.finditer(text):
        u = m.group(0)
        if u.startswith("//") and not re.match(r"//[a-z0-9-]+\.[a-z]{2,}/", u, re.I):
            continue                                   # a comment or regex, not a host
        if any(u.startswith(p) for p in NOT_FETCHED) or "127.0.0.1" in u or "localhost" in u:
            continue
        out.append(u)
    return out


def test_docs_and_redoc_are_disabled(client):
    """FastAPI's /docs loads Swagger UI from a CDN (earlier POC defect V9): must be off."""
    for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        assert client.get(path).status_code == 404, path


def test_built_frontend_has_no_external_urls():
    assert (DIST / "index.html").exists(), "build the frontend first (scripts/setup.ps1)"
    bad = {}
    for f in DIST.rglob("*"):
        if f.suffix in (".html", ".js", ".css", ".svg", ".json"):
            found = external_urls(f.read_text("utf-8", errors="replace"))
            if found:
                bad[str(f.relative_to(DIST))] = found[:5]
    assert bad == {}


def test_frontend_sources_load_no_fonts_or_cdn():
    src = REPO / "app" / "frontend"
    for f in [src / "index.html", *(src / "src").rglob("*.ts*"), *(src / "src").rglob("*.css")]:
        text = f.read_text("utf-8")
        assert "@import url(" not in text and "fonts.googleapis" not in text, f
        assert external_urls(text) == [], (f, external_urls(text))


def test_api_responses_have_no_external_urls(client):
    h = as_user(client, "Estimator")
    for path in ("/api/meta", "/api/sources", "/api/rules", "/api/steps", "/api/projects", "/api/open-questions",
                 "/api/uc2/sch?project=SP-01"):
        r = client.get(path, headers=h)
        assert r.status_code == 200, path
        assert external_urls(r.text) == [], path


def test_server_binds_to_localhost_only():
    run = (REPO / "run.py").read_text("utf-8")
    assert 'ap.add_argument("--host", default="127.0.0.1")' in run
    for f in [REPO / "run.py", *(REPO / "scripts").glob("*"), REPO / "app" / "frontend" / "vite.config.ts"]:
        if f.exists():
            assert "0.0.0.0" not in f.read_text("utf-8"), f


def assert_plain_numbers(xlsx: bytes):
    """Every cell is a value, never a formula: read back without recalculation."""
    wb = load_workbook(io.BytesIO(xlsx))
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert c.data_type != "f" and not (isinstance(c.value, str) and c.value.startswith("=")), \
                    f"formula in {ws.title}!{c.coordinate}: {c.value}"
    return wb


def test_uc1a_report_building_total_is_a_plain_number(client):
    """The counter writes BUILDING TOTAL as =SUM(...); the app replaces it with the number (decision 15)."""
    import time
    h = as_user(client, "Estimator")
    bid = client.post("/api/uc1a/batches/stand-in", headers=h).json()["id"]
    for _ in range(300):
        b = client.get(f"/api/uc1a/batches/{bid}").json()
        if all(f["status"] in ("done", "error") for f in b["files"]):
            break
        time.sleep(0.2)
    r = client.get(f"/api/uc1a/batches/{bid}/report.xlsx", headers=h)
    assert r.status_code == 200
    wb = assert_plain_numbers(r.content)
    ws = wb["Building totals"]
    header = [c.value for c in ws[1]]
    col = header.index("BUILDING TOTAL")
    for row in ws.iter_rows(min_row=2):
        levels = [c.value for c in row[2:col]]
        assert row[col].value == sum(v or 0 for v in levels)


def test_pandas_is_below_3():
    """Project constraint: no pandas 3.x (Application Control blocks its DLLs on the demo machine)."""
    import re
    from pathlib import Path
    import pandas
    assert int(pandas.__version__.split(".")[0]) < 3, pandas.__version__
    req = (Path(__file__).resolve().parents[3] / "requirements.txt").read_text()
    pin = re.search(r"^pandas==(\d+)\.", req, re.M)
    assert pin and int(pin.group(1)) < 3
