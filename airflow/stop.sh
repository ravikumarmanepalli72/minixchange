#!/usr/bin/env bash
# Stop the Airflow components started by start.sh.
set -uo pipefail
cd "$(dirname "$0")"
PID_DIR="logs/pids"

for name in airflow-triggerer airflow-dag-processor airflow-scheduler airflow-api-server; do
  pid_file="$PID_DIR/$name.pid"
  [[ -f "$pid_file" ]] || { echo "$name not running"; continue; }
  pid="$(cat "$pid_file")"
  if kill -0 "$pid" 2>/dev/null; then
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid"
    for _ in $(seq 1 30); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 1
    done
    if kill -0 "$pid" 2>/dev/null; then
      echo "$name did not exit, sending SIGKILL"
      kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid"
    fi
    echo "stopped $name (pid $pid)"
  else
    echo "$name not running (stale pid $pid)"
  fi
  rm -f "$pid_file"
done
