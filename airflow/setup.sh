#!/usr/bin/env bash
# One-time setup: Python virtual environment and the Airflow metadata database.
set -euo pipefail
cd "$(dirname "$0")"
[[ -f .env ]] || { cp .env.example .env; echo "Created .env - fill in the passwords in it, then run this again."; exit 1; }
# shellcheck disable=SC1091
source env.sh

AIRFLOW_VERSION=3.3.2
PYTHON="${PYTHON:-$(command -v python3.12 || command -v python3)}"
PYVER="$("$PYTHON" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"

echo "==> Virtual environment (.venv, Python $PYVER)"
[[ -d .venv ]] || "$PYTHON" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYVER}.txt"

echo "==> Airflow metadata database ($AIRFLOW_HOME)"
mkdir -p "$AIRFLOW_HOME"
airflow db migrate >/dev/null

echo
echo "Setup done. Next: make airflow-up   (UI at http://localhost:${AIRFLOW_PORT:-8090})"
