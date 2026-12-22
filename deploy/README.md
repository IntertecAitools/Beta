# Deploying the Beta Industrial platform

One compose file runs everything: storage (Ozone), ingest (NiFi), compute (Spark), query (Trino),
dashboards (Superset), ERP (Odoo) and, for hosting, the app as two containers:

- **backend**  `app/backend` (FastAPI), image from `deploy/backend/Dockerfile`, on 127.0.0.1:8000
- **frontend** `app/frontend` (React, built and served by nginx), image from `deploy/frontend/Dockerfile`,
  on 127.0.0.1:3000; nginx forwards `/api` to the backend

Ports are published on 127.0.0.1 only.

## Server

One Linux VM with Docker: 4 vCPU, 16 GB RAM, 64 GB disk (the stack uses about 6 GB of memory).

## First start

From the repo root:

```
cp .env.example .env                    # then fill in the AWS and admin settings
python3 -I tools/set_admin_password.py  # the app's admin sign-in
python3 -I deploy/install.py            # everything else, about 15 minutes; brings app_data/ if present
```

`deploy/install.py` makes the platform secrets, starts the containers, loads Beta's dataset into the data lake,
builds dashboards D1 to D6, sets up Odoo (Sales, AED, API key) and starts the app. No database is copied between
machines: all data is loaded again from the files in this repo, so no password travels in the zip. It is safe to run
again. The app itself starts empty (no quotations or uploads) until drawings are uploaded.

Open http://127.0.0.1:3000. Then put a reverse proxy with HTTPS (for example Caddy or nginx) in front of
127.0.0.1:3000. Only the frontend needs to be reachable from outside; keep NiFi, Trino, Superset and Odoo internal.

## Passwords

NiFi user `admin`, Superset user `admin`: the passwords are in `.env` (NIFI_PASSWORD, SUPERSET_ADMIN_PASSWORD).
Read them privately, for example `findstr NIFI_PASSWORD .env`. Never commit `.env`.

## Stop and start

```
docker compose --env-file .env -f deploy/docker-compose.yml stop
docker compose --env-file .env -f deploy/docker-compose.yml start
```

Data stays in the named volumes (`docker volume ls | findstr beta`).
