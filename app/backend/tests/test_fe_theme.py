"""Frontend pass, step 4: the theme layer and the labels that must stay visible.

- every colour is defined once, in app/frontend/src/theme.css;
- text colour pairs meet WCAG AA (4.5:1);
- nothing in the frontend loads from another host (fonts are system fonts, no CDN);
- the UC1B submittal disclaimer is in both UC1B exports.
"""
import io
import re
from pathlib import Path

import openpyxl
import pytest
from pypdf import PdfReader

from conftest import as_user

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
SRC = FRONTEND / "src"
DISCLAIMER = "Not Beta-certified: verify against Beta's Selection Software before any customer submittal."

# (text, background) pairs the UI draws text with.
TEXT_PAIRS = [
    ("--c-text", "--c-bg"), ("--c-text", "--c-surface"), ("--c-text", "--c-surface-alt"), ("--c-text", "--c-accent-soft"),
    ("--c-text-muted", "--c-bg"), ("--c-text-muted", "--c-surface"), ("--c-text-muted", "--c-surface-alt"),
    ("--c-text-muted", "--c-warn-bg"),
    ("--c-chrome-text", "--c-chrome"), ("--c-chrome-muted", "--c-chrome"), ("--c-chrome-text", "--c-chrome-chip"),
    ("--c-chrome", "--c-surface"),
    ("--c-accent", "--c-surface"), ("--c-accent", "--c-bg"), ("--c-accent-text", "--c-accent"),
    ("--c-danger-text", "--c-danger-bg"), ("--c-warn-text", "--c-warn-bg"), ("--c-ok-text", "--c-ok-bg"),
    ("--c-info-text", "--c-info-bg"), ("--c-text", "--c-warn-bg"), ("--c-text", "--c-info-bg"), ("--c-text", "--c-danger-bg"),
    ("--c-cls-certified-text", "--c-cls-certified-bg"), ("--c-cls-fromcert-text", "--c-cls-fromcert-bg"),
    ("--c-cls-betadata-text", "--c-cls-betadata-bg"), ("--c-cls-derived-text", "--c-cls-derived-bg"),
    ("--c-cls-standin-text", "--c-cls-standin-bg"), ("--c-cls-synthetic-text", "--c-cls-synthetic-bg"),
    ("--c-cls-illustr-text", "--c-cls-illustr-bg"), ("--c-cls-default-text", "--c-cls-default-bg"),
    ("--c-illustr-row-text", "--c-illustr-row-bg"),
    # Home cards (mockup layout): white on each use-case colour, text on each soft tint; sidebar
    ("--c-accent-text", "--c-uc1a"), ("--c-accent-text", "--c-uc1b"), ("--c-accent-text", "--c-uc2"), ("--c-accent-text", "--c-uc3"),
    ("--c-uc1a", "--c-uc1a-soft"), ("--c-uc1b", "--c-uc1b-soft"), ("--c-uc2", "--c-uc2-soft"), ("--c-uc3", "--c-uc3-soft"),
    ("--c-chrome-text", "--c-accent"), ("--c-text", "--c-accent-soft"),
    ("--c-accent-text", "--c-danger-strong"),   # "Reset demo data" button
    ("--c-side-text", "--c-side-bg"), ("--c-side-muted", "--c-side-bg"), ("--c-side-active-text", "--c-side-active-bg"),
]


def tokens(theme: str = "light") -> dict[str, str]:
    """The light theme is the first :root block; the dark theme overrides it in :root[data-theme="dark"]."""
    css = (SRC / "theme.css").read_text(encoding="utf-8")
    light, _, dark = css.partition(':root[data-theme="dark"]')
    pick = lambda text: dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})\s*;", text))
    out = pick(light)
    return out if theme == "light" else {**out, **pick(dark)}


def luminance(hex_: str) -> float:
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("fg,bg", TEXT_PAIRS)
def test_text_pairs_meet_wcag_aa(fg, bg, theme):
    t = tokens(theme)
    ratio = contrast(t[fg], t[bg])
    assert ratio >= 4.5, f"{fg} {t[fg]} on {bg} {t[bg]}: {ratio:.2f}:1"


def test_colours_live_only_in_theme_css():
    hexcol = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b")
    offenders = []
    for p in list(SRC.rglob("*.css")) + list(SRC.rglob("*.tsx")) + list(SRC.rglob("*.ts")):
        if p.name == "theme.css":
            continue
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("//")[0]
            if hexcol.search(code):
                offenders.append(f"{p.relative_to(SRC)}:{i}: {line.strip()}")
    assert offenders == []


def test_no_external_urls_in_the_frontend():
    url = re.compile(r"(?:https?:)?//(?!127\.0\.0\.1)[a-z0-9.-]+\.[a-z]{2,}", re.I)
    files = [FRONTEND / "index.html", *SRC.rglob("*.css"), *SRC.rglob("*.ts"), *SRC.rglob("*.tsx")]
    dist = FRONTEND / "dist"
    if dist.exists():
        files += [*dist.rglob("*.html"), *dist.rglob("*.css")]
    hits = []
    for p in files:
        for line in p.read_text(encoding="utf-8").splitlines():
            if re.search(r"@import|url\(|<link|<script", line) and url.search(line):
                hits.append(f"{p.name}: {line.strip()[:120]}")
    assert hits == []
    css = (SRC / "theme.css").read_text(encoding="utf-8")
    assert "@font-face" not in css and "@import" not in css


def test_quantity_badge_says_demo_default_source_unverified():
    assert 'demo_default: "Demo default, source unverified"' in (SRC / "components" / "Badge.tsx").read_text(encoding="utf-8")


def _schedule(client):
    from test_m3b_schedule import _upload, _xlsx
    return _upload(client, _xlsx([["Type", "Size", "Airflow", "NR"], ["SLBG", "2000x100", 150, "NR 35"]])).json()


def test_uc1b_excel_export_carries_the_submittal_disclaimer(client):
    s = _schedule(client)
    r = client.get(f"/api/uc1b/schedules/{s['id']}/export.xlsx", headers=as_user(client, "Estimator"))
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert wb["Notes"]["A1"].value == DISCLAIMER


def test_uc1b_pdf_export_carries_the_submittal_disclaimer(client):
    s = _schedule(client)
    r = client.get(f"/api/uc1b/schedules/{s['id']}/export.pdf", headers=as_user(client, "Estimator"))
    text = " ".join(" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(r.content)).pages)
    assert text.count("Not Beta-certified: verify against Beta's Selection Software before any customer submittal") >= 2


def test_uc1b_screens_show_the_disclaimer():
    from_component = (SRC / "components" / "Disclaimer.tsx").read_text(encoding="utf-8")
    assert DISCLAIMER in from_component
    for page in ("Uc1bSingle.tsx", "Uc1bSchedule.tsx"):
        assert "<Disclaimer />" in (SRC / "pages" / page).read_text(encoding="utf-8")
