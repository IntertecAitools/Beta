"""Local Odoo for the ERP step (UC3 approved quotation -> Odoo sale.order). Idempotent; run from anywhere:

    python -I tools/odoo/setup.py

1. passwords: ODOO_DB_PASSWORD and ODOO_ADMIN_PASSWORD are generated into the untracked .env if missing;
2. containers: beta-odoo-db (postgres:17-alpine) and beta-odoo (odoo:18) on 127.0.0.1:8069 (tools/odoo/docker-compose.yml);
3. database "beta": Sales installed, no demo data, company currency and price lists AED, no default sales tax;
4. API key: an Odoo API key for the admin user, written to .env with ODOO_URL, ODOO_DB, ODOO_USER, ODOO_API_KEY.
No password or key is printed.
"""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"
# the platform's own stack (deploy/docker-compose.yml): only its Odoo services are started here
COMPOSE = ["docker", "compose", "--env-file", str(ENV), "-f", str(ROOT / "deploy" / "docker-compose.yml")]
SERVICES = ["odoo-db", "odoo"]
DB = "beta"
DBARGS = '--db_host odoo-db --db_user odoo --db_password "$PASSWORD"'


def env_values() -> dict:
    out = {}
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    return out


def set_env(**kv: str) -> None:
    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    keep = [l for l in lines if l.split("=", 1)[0].strip() not in kv]
    ENV.write_text("\n".join(keep + [f"{k}={v}" for k, v in kv.items()]) + "\n", encoding="utf-8")


def run(args: list[str], stdin: str | None = None) -> str:
    r = subprocess.run(args, input=stdin, capture_output=True, text=True, env=dict(os.environ, MSYS_NO_PATHCONV="1"))
    if r.returncode != 0:
        raise SystemExit(f"failed: {' '.join(args[:6])}...\n{r.stderr[-1500:]}")
    return r.stdout


def in_odoo(cmd: str, stdin: str | None = None) -> str:
    return run(["docker", "exec", "-i", "beta-odoo", "sh", "-c", cmd], stdin)


SHELL = r"""
import sys
env.cr.commit()
admin = env.ref("base.user_admin")
admin.write({"password": sys.stdin_admin_password})
aed = env["res.currency"].with_context(active_test=False).search([("name", "=", "AED")], limit=1)
aed.active = True
company = env.ref("base.main_company")
if company.currency_id != aed:
    company.currency_id = aed
# prices in AED (the price list Odoo creates at install is in USD)
for pl in env["product.pricelist"].with_context(active_test=False).search([]):
    pl.currency_id = aed
# no default sales tax: the generic chart's 15% is not UAE VAT; VAT follows Beta's own fiscal setup
company.account_sale_tax_id = False
env["product.template"].with_context(active_test=False).search([]).write({"taxes_id": [(5, 0, 0)]})
for so in env["sale.order"].search([("state", "=", "draft"), ("client_order_ref", "like", "Q-BI-%")]):
    so.order_line.write({"tax_id": [(5, 0, 0)]})
    if so.currency_id != aed:      # the order keeps the currency it was created with; re-read the price list
        pl = so.pricelist_id
        so.pricelist_id = False
        so.pricelist_id = pl
        so.currency_id = aed
key = ""
if sys.stdin_need_key:
    Keys = env["res.users.apikeys"].with_user(admin)
    try:
        key = Keys._generate("rpc", "Beta Design-to-Quote app", None)
    except TypeError:
        key = Keys._generate("rpc", "Beta Design-to-Quote app")
env.cr.commit()
print("APIKEY=" + key)
"""


def main() -> int:
    v = env_values()
    new = {k: secrets.token_urlsafe(24) for k in ("ODOO_DB_PASSWORD", "ODOO_ADMIN_PASSWORD") if not v.get(k)}
    if new:
        set_env(**new)
        v = env_values()
    run(COMPOSE + ["up", "-d"] + SERVICES)
    print("containers: beta-odoo-db, beta-odoo up", flush=True)
    for _ in range(60):
        try:
            urllib.request.urlopen("http://127.0.0.1:8069/web/webclient/version_info", data=b"{}", timeout=5)
            break
        except OSError:
            time.sleep(3)
    exists = run(["docker", "exec", "beta-odoo-db", "psql", "-U", "odoo", "-d", "postgres", "-tAc",
                  f"SELECT 1 FROM pg_database WHERE datname='{DB}'"]).strip()
    if exists != "1":
        print("database beta: installing Sales (a few minutes)...", flush=True)
        in_odoo(f"odoo {DBARGS} -d {DB} -i sale_management --without-demo=all --stop-after-init --no-http")
    need_key = not v.get("ODOO_API_KEY")
    script = (f"sys.stdin_admin_password = {v['ODOO_ADMIN_PASSWORD']!r}\nsys.stdin_need_key = {need_key}\n"
              + SHELL.replace("import sys\n", "", 1))
    out = in_odoo(f"odoo shell {DBARGS} -d {DB} --no-http --log-level=warn", "import sys\n" + script)
    key = next((l.split("=", 1)[1].strip() for l in out.splitlines() if l.startswith("APIKEY=")), "")
    if need_key and not key:
        raise SystemExit("Odoo did not return an API key")
    vals = dict(ODOO_URL="http://127.0.0.1:8069", ODOO_DB=DB, ODOO_USER="admin")
    if key:
        vals["ODOO_API_KEY"] = key
    set_env(**vals)
    print("database beta ready: Sales installed, currency AED; .env has ODOO_URL, ODOO_DB, ODOO_USER, ODOO_API_KEY")
    return 0


if __name__ == "__main__":
    sys.exit(main())
