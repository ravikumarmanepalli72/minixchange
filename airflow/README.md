# MiniXchange: Airflow (orchestration)

Airflow runs the batch side of the architecture: the **end-of-day load** from Postgres into
ClickHouse. The dbt run and the backups from the architecture slide come next (see
[ROADMAP.md](../ROADMAP.md)).

## The DAG: `minixchange_eod_load`

Runs daily for the UTC day that just ended:

```
create_tables ──┬── load_dimensions (symbols, users) ──┐
                ├── load_orders ───────────────────────┼── verify
                └── load_trades ───────────────────────┘
```

| ClickHouse table (database `minixchange`) | Source | How it is loaded |
|---|---|---|
| `raw_orders` | orders updated that day | ReplacingMergeTree on `updated_at`: the newest version wins. Query with `FINAL` |
| `raw_trades` | trades executed that day | the day's partition is dropped, then reloaded |
| `raw_symbols`, `raw_users` | full tables | replaced in full; `users.password_hash` is never read |

- **Safe to repeat:** rerunning a day, clearing a task or backfilling gives the same result.
- **`verify` fails the run** when counts differ between Postgres and ClickHouse (trades and
  dimensions must match exactly; orders may be higher in ClickHouse, never lower).
- **Old versions of an order** stay in `raw_orders` until ClickHouse merges them in the
  background, so `count()` can exceed the number of orders. `SELECT ... FROM raw_orders FINAL`
  always returns one row per order.
- Table definitions are in `sql/01_clickhouse_raw.sql`. Stocks and users come from the
  Postgres tables, nothing is hard-coded.

## Setup

1. **Read-only Postgres role** (one time, needs sudo). Pick a password:
   ```bash
   sudo -u postgres psql -v pw='your-password' -d minixchange -f airflow/sql/00_airflow_ro_role.sql
   ```
2. **Configure:** `cp airflow/.env.example airflow/.env`, then fill in `POSTGRES_PASSWORD` (the
   password from step 1) and the ClickHouse settings.
3. **Install:** `make airflow-setup` (virtual environment in `airflow/.venv`, Airflow 3.3.2).
4. **Start ClickHouse** if it is not running, then `make airflow-up`.
5. Open http://localhost:8090 (no login: local development only, listens on localhost).
   The DAG starts paused; unpause it to run on schedule.

`make airflow-down` stops Airflow.

## Running it

| Goal | Command |
|---|---|
| Run one data day now | `make airflow-test DAY=2026-11-21` (no scheduler needed) |
| Backfill several days | `cd airflow && source env.sh && airflow backfill create --dag-id minixchange_eod_load --from-date 2026-11-21 --to-date 2026-11-28` |
| Look at the data | `clickhouse-client` then `SELECT * FROM minixchange.raw_trades` |

A scheduled or backfill run named for the date *D* loads day *D*. A manual run (`airflow dags
test`, the UI's Trigger button) loads the day **before** the date you give it, which is why
`make airflow-test` takes the data day and adds one for you.

## Files

```
airflow/
  dags/minixchange_eod_load.py   the DAG
  dags/include/                  settings, ClickHouse and Postgres helpers
  sql/                           ClickHouse tables, Postgres role
  env.sh setup.sh start.sh stop.sh
  .env.example                   copy to .env (ignored by git)
```
