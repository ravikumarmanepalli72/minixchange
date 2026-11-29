#!/usr/bin/env bash
# Print the versions of the software MiniXchange uses, to compare with README.Technologies.MD.
# Anything not installed or not running is shown as "-".
cd "$(dirname "$0")/.."

v() { printf '%-26s %s\n' "$1" "${2:--}"; }
first() { local out; out="$("$@" 2>/dev/null | head -1)"; echo "$out"; }
pip_ver() { podman exec minix-webapp pip list 2>/dev/null | awk -v p="$1" 'tolower($1)==tolower(p) {print $2}'; }

echo "== Platform"
v "Ubuntu"          "$(. /etc/os-release && echo "$VERSION_ID LTS")"
v "WSL"             "$(wsl.exe --version 2>/dev/null | tr -d '\0\r' | awk -F': ' '/^WSL version/ {print $2}')"
v "Podman"          "$(podman --version 2>/dev/null | awk '{print $3}')"
v "podman-compose"  "$(podman-compose --version 2>/dev/null | awk '/podman-compose version/ {print $3}')"
v "Buildah"         "$(dpkg -l buildah 2>/dev/null | awk '/^ii/ {print $3}')"

echo "== Web app (container)"
v "Python"          "$(podman exec minix-webapp python --version 2>/dev/null | awk '{print $2}')"
for p in fastapi starlette uvicorn pydantic Jinja2 psycopg psycopg-pool python-multipart itsdangerous python-dotenv; do
    v "$p" "$(pip_ver "$p")"
done

echo "== Data and streaming"
v "PostgreSQL"      "$(psql --version 2>/dev/null | awk '{print $3}')"
v "ClickHouse"      "$(clickhouse --version 2>/dev/null | head -1 | awk '{print $4}')"
v "Kafka"           "$(ls ~/kafka/libs 2>/dev/null | sed -n 's/^kafka-clients-\(.*\)\.jar$/\1/p')"
v "Java"            "$(java -version 2>&1 | awk -F'"' '/version/ {print $2}')"
v "Airflow (airflow/.venv)" "$(airflow/.venv/bin/airflow version 2>/dev/null | tail -1)"
v "Airflow (airflow_venv)" "$(~/airflow_venv/bin/airflow version 2>/dev/null | tail -1)"
v "Airflow (de-env)"       "$(~/de-env/bin/airflow version 2>/dev/null | tail -1)"
v "dbt-core (de-env)"      "$(~/de-env/bin/pip list 2>/dev/null | awk '$1=="dbt-core" {print $2}')"

echo "== Dashboards"
v "Grafana"         "$(curl -s -m 3 localhost:3000/api/health 2>/dev/null | sed -n 's/.*"version": "\([^"]*\)".*/\1/p')"
v "Grafana ClickHouse plugin" "$(python3 -c "import json;print(json.load(open('/var/lib/grafana/plugins/grafana-clickhouse-datasource/plugin.json'))['info']['version'])" 2>/dev/null)"
v "DBeaver"         "$(ls '/mnt/c/Program Files/DBeaver/plugins' 2>/dev/null | sed -n 's/^org\.jkiss\.dbeaver\.core_\([0-9]*\.[0-9]*\.[0-9]*\)\..*/\1/p' | head -1)"

echo "== Developer tools"
v "Git"             "$(git --version | awk '{print $3}')"
v "GitHub CLI"      "$(gh --version 2>/dev/null | head -1 | awk '{print $3}')"
v "GNU Make"        "$(make --version | head -1 | awk '{print $3}')"
v "curl"            "$(curl --version | head -1 | awk '{print $2}')"
v "OpenSSL"         "$(openssl version | awk '{print $2}')"
v "Node.js"         "$(node --version 2>/dev/null | tr -d v)"
v "Python (host)"   "$(python3 --version | awk '{print $2}')"
