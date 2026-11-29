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

## The DAG: `minixchange_intraday_load`

Runs every 15 minutes (at :00, :15, :30, :45) for the 15-minute interval that just ended:

```
create_tables ──┬── load_orders ──┬── verify
                └── load_trades ──┘
```

It fills the same `raw_orders` and `raw_trades` tables as the end-of-day load, so ClickHouse is at
most about 15 minutes behind Postgres.

- **Orders:** the ones updated in the interval are inserted; the newest version wins (`FINAL`).
- **Trades:** the interval's rows are deleted, then reloaded, so a re-run does not duplicate them.
- **Symbols and users** are left to the end-of-day load.
- **The EOD load reconciles:** it reloads the whole day, which corrects a row that was committed
  just after its interval closed. Avoid running a backfill of this DAG at midnight, while the EOD
  load replaces the same day.
- `verify` compares counts for the interval, like the EOD one.

Try one interval without the scheduler (the manual run loads the 15 minutes **before** the
slot the date falls in, so `14:15` loads 14:00 to 14:15):
`cd airflow && source env.sh && airflow dags test minixchange_intraday_load 2026-11-28T14:15:00+00:00`

## The DAG: `minixchange_s3_backup`

Runs daily for the UTC day that just ended and writes to the S3 bucket (`S3_BUCKET`):

```
prepare_bucket ──┬── backup_orders ───┐
                 ├── backup_trades ───┤
                 ├── backup_dimensions┼── verify
                 └── dump_postgres ───┘
```

| Object | Content |
|---|---|
| `backups/parquet/{orders,trades}/dt=<day>/` | orders updated and trades executed that day |
| `backups/parquet/{symbols,users}/dt=<day>/` | full tables (users without password hashes) |
| `backups/postgres/dt=<day>/minixchange.dump` | `pg_dump` of the whole database. **It contains password hashes.** |

- **Safe to repeat:** a re-run overwrites that day's objects.
- **Expiry:** `prepare_bucket` creates the bucket and expires `backups/` after `S3_RETENTION_DAYS` (30).
- **`verify`** re-reads every Parquet file, compares its row count with Postgres, and runs
  `pg_restore --list` on the dump.
- Run one day: `make airflow-test-backup DAY=2026-11-28`.

### S3 storage

- **Local (default):** `make s3-up` starts RustFS in Podman (API http://localhost:9100, console
  http://localhost:9101). Keys are in `rustfs/.env` (copy `rustfs/.env.example`); use the same
  values as `S3_ACCESS_KEY` and `S3_SECRET_KEY` in `airflow/.env`. Data is kept in the Podman volume
  `rustfs_rustfs-data`, so `make s3-down` does not delete it.
- **AWS S3:** create the bucket and an IAM user allowed `s3:ListBucket` on the bucket and
  `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on `bucket/*` (plus `s3:PutLifecycleConfiguration`
  and `s3:CreateBucket` if the DAG should set them up), then set in `airflow/.env`: empty `S3_ENDPOINT`,
  `S3_BUCKET`, `S3_REGION`, and the IAM user's `S3_ACCESS_KEY` / `S3_SECRET_KEY`. No code changes.
- **RustFS console (web UI):** open http://localhost:9101/rustfs/console/ (the bare
  `http://localhost:9101` may show a blank page). Log in with the access key from `rustfs/.env`
  (`RUSTFS_ACCESS_KEY`, `minixadmin` by default) and its `RUSTFS_SECRET_KEY`. Browse the bucket
  `minixchange-backups` for `backups/parquet/...` and `backups/postgres/...`, and download files from there.
- Not reachable? Run `make s3-up` and check `podman ps` shows `minix-rustfs`. The console listens on
  `127.0.0.1` only; if the Windows browser cannot reach it, run `wsl --shutdown` from Windows and start WSL again.
- Read the Parquet files from ClickHouse with `s3(...)`, or with DuckDB or pandas.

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
  dags/minixchange_eod_load.py        daily load
  dags/minixchange_intraday_load.py   15-minute load
  dags/minixchange_s3_backup.py       daily backup to S3
  dags/include/                  settings, ClickHouse and Postgres helpers, shared load code
  sql/                           ClickHouse tables, Postgres role
  env.sh setup.sh start.sh stop.sh
  .env.example                   copy to .env (ignored by git)
```
