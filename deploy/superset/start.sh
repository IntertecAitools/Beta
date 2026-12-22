#!/usr/bin/env bash
# Prepares Superset, then starts it. Every step is safe to repeat on each start.
set -euo pipefail

superset db upgrade
# Fails harmlessly when the account already exists.
superset fab create-admin --username "$SUPERSET_ADMIN_USERNAME" --password "$SUPERSET_ADMIN_PASSWORD" \
  --firstname Beta --lastname Admin --email admin@beta.local || true
superset init
# Read-only connection to Beta's silver and gold tables.
superset set-database-uri --database_name Trino --uri "trino://trino@trino:8080/iceberg"

exec /app/docker/entrypoints/run-server.sh
