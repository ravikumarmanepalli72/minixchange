#!/usr/bin/env bash
# Start the Airflow components in the background. ClickHouse must already be running.
set -euo pipefail
cd "$(dirname "$0")"
# shellcheck disable=SC1091
source env.sh

PID_DIR="$AIRFLOW_PROJECT_DIR/logs/pids"
LOG_DIR="$AIRFLOW_PROJECT_DIR/logs"
mkdir -p "$PID_DIR" "$LOG_DIR"

start_bg() {  # start_bg <name> <command...>
  local name="$1"; shift
  local pid_file="$PID_DIR/$name.pid"
  if [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
    echo "$name already running (pid $(cat "$pid_file"))"
    return
  fi
  # setsid gives each service its own process group so stop.sh can end its children too
  setsid nohup "$@" >>"$LOG_DIR/$name.log" 2>&1 </dev/null &
  echo $! >"$pid_file"
  echo "started $name (pid $!) -> logs/$name.log"
}

if curl -sf "http://$CLICKHOUSE_HOST:$CLICKHOUSE_PORT/ping" >/dev/null; then
  echo "ClickHouse ok ($CLICKHOUSE_HOST:$CLICKHOUSE_PORT)"
else
  echo "ClickHouse is not answering on $CLICKHOUSE_HOST:$CLICKHOUSE_PORT - the DAGs will fail until it is up." >&2
fi

[[ -f "$AIRFLOW_HOME/airflow.db" ]] || airflow db migrate >/dev/null
for c in api-server scheduler dag-processor triggerer; do
  start_bg "airflow-$c" airflow "$c"
done

echo
echo "Airflow UI:  http://localhost:${AIRFLOW_PORT:-8090}   (no login: local development only)"
echo "Stop with:   make airflow-down"
