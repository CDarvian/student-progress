#!/usr/bin/env bash
# Initialize PostgreSQL schema on the DB host; no password is stored here.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo 'Run: sudo bash scripts/init_db.sh'; exit 1; }
PROJECT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
{
    sed '/^\\ir /,$d' "$PROJECT_DIR/scripts/init_db.sql"
    cat "$PROJECT_DIR/app/schema.sql"
    sed '1,/^\\ir /d' "$PROJECT_DIR/scripts/init_db.sql"
} | runuser -u postgres -- psql -X -v ON_ERROR_STOP=1 -d postgres
