#!/usr/bin/env bash
# Shared environment for the Airflow scripts. Source it, don't run it.
# Loads .env and points Airflow at this folder's own AIRFLOW_HOME and dags/.

AIRFLOW_PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export AIRFLOW_PROJECT_DIR

if [[ ! -f "$AIRFLOW_PROJECT_DIR/.env" ]]; then
  echo "Missing $AIRFLOW_PROJECT_DIR/.env - copy .env.example to .env and fill in the passwords." >&2
  return 1 2>/dev/null || exit 1
fi
set -a
# shellcheck disable=SC1091
source "$AIRFLOW_PROJECT_DIR/.env"
set +a

export AIRFLOW_HOME="$AIRFLOW_PROJECT_DIR/.airflow"
export AIRFLOW__CORE__DAGS_FOLDER="$AIRFLOW_PROJECT_DIR/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=True
# Local development only: no login page, so listen on localhost only.
export AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS=True
export AIRFLOW__API__HOST=127.0.0.1
export AIRFLOW__API__PORT="${AIRFLOW_PORT:-8090}"
export AIRFLOW__API__BASE_URL="http://localhost:${AIRFLOW_PORT:-8090}"
# Task workers report back through the api-server, so this must follow the port above.
export AIRFLOW__CORE__EXECUTION_API_SERVER_URL="http://localhost:${AIRFLOW_PORT:-8090}/execution/"
# Pick up new or edited DAG files quickly.
export AIRFLOW__DAG_PROCESSOR__REFRESH_INTERVAL=30

export PATH="$AIRFLOW_PROJECT_DIR/.venv/bin:$PATH"
# DAGs import shared code as `include.*` from dags/include/.
export PYTHONPATH="$AIRFLOW_PROJECT_DIR/dags${PYTHONPATH:+:$PYTHONPATH}"
