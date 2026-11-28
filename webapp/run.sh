#!/usr/bin/env bash
# Start the MiniXchange web app on http://localhost:8000
set -euo pipefail
cd "$(dirname "$0")"

if ! pg_isready -q -h localhost -p 5432; then
    echo "PostgreSQL is not running. Start it with: sudo systemctl start postgresql" >&2
    exit 1
fi

[[ -f .env ]] || cp .env.example .env
[[ -d .venv ]] || { python3 -m venv .venv && .venv/bin/pip install -r requirements.txt; }

exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 "$@"
