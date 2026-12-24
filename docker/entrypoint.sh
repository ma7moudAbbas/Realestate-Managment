#!/bin/bash
set -euo pipefail

export DB_HOST="${DB_HOST:-db}"
export DB_PORT="${DB_PORT:-5432}"
export DB_USER="${DB_USER:-odoo}"
export DB_PASSWORD="${DB_PASSWORD:-odoo}"
export DB_NAME="${DB_NAME:-realestate}"

echo "Waiting for PostgreSQL at ${DB_HOST}:${DB_PORT}..."
until python3 -c '
import os, psycopg2
conn = psycopg2.connect(
    dbname="postgres",
    user=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    host=os.environ["DB_HOST"],
    port=os.environ["DB_PORT"],
)
conn.close()
' 2>/dev/null; do
    sleep 2
done

if ! python3 -c '
import os, sys, psycopg2
conn = psycopg2.connect(
    dbname=os.environ["DB_NAME"],
    user=os.environ["DB_USER"],
    password=os.environ["DB_PASSWORD"],
    host=os.environ["DB_HOST"],
    port=os.environ["DB_PORT"],
)
cur = conn.cursor()
cur.execute("SELECT state FROM ir_module_module WHERE name = %s", ("real_estate",))
row = cur.fetchone()
sys.exit(0 if row and row[0] == "installed" else 1)
' 2>/dev/null; then
    echo "Initializing database '${DB_NAME}' with demo data..."
    odoo -c /etc/odoo/odoo.conf \
        --database="${DB_NAME}" \
        --db_host="${DB_HOST}" \
        --db_port="${DB_PORT}" \
        --db_user="${DB_USER}" \
        --db_password="${DB_PASSWORD}" \
        --init=real_estate \
        --stop-after-init
fi

exec odoo -c /etc/odoo/odoo.conf \
    --database="${DB_NAME}" \
    --db-filter="^${DB_NAME}$" \
    --db_host="${DB_HOST}" \
    --db_port="${DB_PORT}" \
    --db_user="${DB_USER}" \
    --db_password="${DB_PASSWORD}"
