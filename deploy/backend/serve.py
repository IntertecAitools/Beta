"""Backend container entry point: loads /srv/.env (mounted read-only; values kept exactly, real environment
variables win, as in run.py) and serves the API on 0.0.0.0:8000 inside the container."""
import os
import sys
from pathlib import Path

env = Path("/srv/.env")
if env.exists():
    for line in env.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
os.environ.setdefault("BETA_UC5_ENGINE", "prism")
sys.path.insert(0, "/srv/app/backend")

import uvicorn  # noqa: E402
from beta_demo.api import create_app  # noqa: E402

uvicorn.run(create_app(), host="0.0.0.0", port=8000, log_level="warning")
