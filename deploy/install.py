"""One-command install of the Beta Industrial platform on a new machine, from the repo root:

    python3 -I deploy/install.py

Nothing is copied from another machine: every dataset is loaded again from the files in this repo.
1. secrets: tools/stack_env.py adds any missing platform secrets to the untracked .env (never printed);
2. data platform: Ozone, NiFi, Spark, Trino, Superset, Odoo containers;
3. Beta's dataset: bronze, silver, gold in the data lake (tools/prism_load.py, about 6 minutes);
4. dashboards D1 to D6 in Superset (tools/superset_dashboards.py);
5. Odoo: database "beta" with Sales, AED, and the API key the app uses (tools/odoo/setup.py);
6. the app: backend and frontend containers, on 127.0.0.1:3000; the app data packed in app_data/ (quotations,
   drawing uploads, partner requests) is put in place first, only when the server has no app data yet.
Safe to run again: each step skips what is already there.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
COMPOSE = ["docker", "compose", "--env-file", str(ENV), "-f", str(ROOT / "deploy" / "docker-compose.yml")]
PY = [sys.executable, "-I"]


def step(title: str, args: list[str]) -> None:
    print(f"\n== {title}", flush=True)
    if subprocess.run(args, cwd=ROOT).returncode != 0:
        raise SystemExit(f"Stopped at: {title}. Fix the message above, then run this script again.")


def wait(url: str, what: str, minutes: int = 10) -> None:
    print(f"   waiting for {what}...", flush=True)
    end = time.time() + minutes * 60
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=5)
            return
        except urllib.error.HTTPError:
            return                      # it answers: up
        except OSError:
            time.sleep(5)
    raise SystemExit(f"{what} did not start within {minutes} minutes (docker compose logs shows why).")


def restore_app_data() -> None:
    """Copy app_data/ into the app's data volume, once: skipped when the server already has app data."""
    src = ROOT / "app_data"
    if not (src / "beta_demo.sqlite").exists():
        return
    step("Prepare the app's data volume", COMPOSE + ["--profile", "app", "create", "backend"])
    has = subprocess.run(["docker", "cp", "beta-backend:/data/state/beta_demo.sqlite", "-"],
                         capture_output=True).returncode == 0
    if has:
        print("   the server already has app data: app_data/ is not copied over it", flush=True)
        return
    step("Bring the app data (quotations, uploads, requests)", ["docker", "cp", f"{src}{os.sep}.", "beta-backend:/data/state/"])


def main() -> int:
    if not ENV.exists():
        raise SystemExit("No .env: copy .env.example to .env and fill in the AWS and admin settings first.")
    step("Secrets in .env", PY + ["tools/stack_env.py"])
    step("Data platform containers", COMPOSE + ["up", "-d"])
    wait("http://127.0.0.1:9878/", "Ozone S3 gateway")
    wait("http://127.0.0.1:8085/v1/info", "Trino")
    wait("http://127.0.0.1:8088/health", "Superset")
    step("Beta's dataset into the data lake", PY + ["tools/prism_load.py"])
    step("Dashboards D1 to D6", PY + ["tools/superset_dashboards.py"])
    step("Odoo database and API key", PY + ["tools/odoo/setup.py"])
    step("Build the app", COMPOSE + ["--profile", "app", "build"])
    restore_app_data()
    step("The app", COMPOSE + ["--profile", "app", "up", "-d"])
    wait("http://127.0.0.1:3000/", "the app")
    print("\nDone. Open http://127.0.0.1:3000 (sign in with the admin set by tools/set_admin_password.py).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
