"""Paths and settings. Everything is local; nothing here points at PRISM IDP."""
import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCS_DIR = Path(os.environ.get("BETA_DOCS_DIR", REPO_ROOT / "docs" / "beta"))
STATE_DIR = Path(os.environ.get("BETA_STATE_DIR", REPO_ROOT / "app" / "state"))
FRONTEND_DIST = REPO_ROOT / "app" / "frontend" / "dist"
APP_INPUTS_DIR = Path(__file__).resolve().parent / "demo_inputs"
# Demo mode: the header shows the demo-user picker (no authentication). Login is not built (feature AUTH-LOGIN).
DEMO_MODE = os.environ.get("BETA_DEMO_MODE", "1").strip().lower() not in ("0", "false", "no", "off")
# Seed the canonical demo quotation into a fresh state (demo mode only). Tests switch this off (conftest.py).
SEED_DEMO = DEMO_MODE and os.environ.get("BETA_SEED_DEMO", "1").strip().lower() not in ("0", "false", "no", "off")
