#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 -m venv .venv
.venv/bin/python -m pip install -r lab3/requirements.txt
if [[ "${1:-}" == "--dependencies-only" ]]; then
  exit 0
fi
if [[ ! -f .env ]]; then
  cp .env.example .env
fi
if [[ ! -f lab3/.env.test ]]; then
  cp lab3/.env.example lab3/.env.test
fi
printf '%s\n' 'Dependencies installed. Configure DATABASE_URL and ADMIN_PASSWORD in .env.'
printf '%s\n' 'Configure a separate *_lab3_test database in lab3/.env.test, then run make migrate and make verify.'

.venv/bin/python -m lab3.scripts.migrate
.venv/bin/python -m scripts.bootstrap_admin
