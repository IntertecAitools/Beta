"""Start the demo: `py run.py` (after scripts/setup.ps1 once).

Serves the API and the built web app on one port. Builds the frontend if dist/ is missing
(or with --rebuild). Re-launches itself inside .venv when started from another interpreter.
"""
import argparse
import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
FRONTEND = ROOT / "app" / "frontend"


def main():
    if VENV_PY.exists() and Path(sys.prefix).resolve() != (ROOT / ".venv").resolve():
        sys.exit(subprocess.call([str(VENV_PY), __file__, *sys.argv[1:]]))

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--rebuild", action="store_true", help="rebuild the frontend first")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()

    if a.rebuild or not (FRONTEND / "dist" / "index.html").exists():
        npm = shutil.which("npm")
        if not npm:
            sys.exit("npm not found: install Node.js 20+ and run scripts/setup.ps1")
        if not (FRONTEND / "node_modules").exists():
            subprocess.check_call([npm, "ci"], cwd=FRONTEND)
        subprocess.check_call([npm, "run", "build"], cwd=FRONTEND)

    # Settings from the untracked .env (for example the Odoo connection); real environment variables win.
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    # UC5 answers through PRISM (Trino) when it is up; the dataset files are the fallback.
    os.environ.setdefault("BETA_UC5_ENGINE", "prism")
    sys.path.insert(0, str(ROOT / "app" / "backend"))
    import uvicorn
    from beta_demo.api import create_app

    url = f"http://{a.host}:{a.port}"
    print(f"Beta demo running at {url}  (Ctrl+C to stop)")
    if not a.no_browser:
        webbrowser.open(url)
    uvicorn.run(create_app(), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
