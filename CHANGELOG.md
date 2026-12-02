# Changelog

Newest first. Add new work under **Unreleased**, then move it under a dated heading when it is
merged.

## Unreleased
- Java risk service skeleton (`riskservice/`): Spring Boot 3.5.16 on Java 21, built and run in a container
  (no Java or Maven needed on the machine), `/actuator/health` on `localhost:8082` (503 `DOWN` when Postgres is
  unreachable). New commands `make risk-up`, `risk-down`, `risk-logs`, `risk-health`. No order check yet.
- New Postgres table `risk_limits` (default row plus per-symbol overrides) for the Java risk service, created by
  `webapp/sql/01_schema.sql` with starting limits: 10 000 shares, 1 000 000 notional, 10% price band, 50 open orders.
- Added `riskservice/`: OpenAPI contract (`openapi.yaml`) and build plan for a Java (Spring Boot) web
  service that the web app calls before placing an order (pre-trade check, symbol summary). Roadmap
  section "Java risk service". No Java code yet. Listed RustFS and the planned risk service ports.
- Documented how to open the RustFS console (`http://localhost:9101/rustfs/console/`, login and troubleshooting).
- New DAG `minixchange_s3_backup`: daily Parquet files (orders, trades, symbols, users) and a full
  `pg_dump` in an S3 bucket, 30-day expiry, with a `verify` step that re-reads the files.
- Local S3-compatible storage with RustFS (`rustfs/compose.yaml`, `make s3-up`, `make s3-down`,
  API `localhost:9100`, console `localhost:9101`); `make airflow-test-backup DAY=` runs one day.
- `S3_*` settings in `airflow/.env`; `boto3` and `pyarrow` added to the Airflow requirements.
- Airflow introduced (`airflow/`): own virtual environment (Airflow 3.3.2), `make airflow-setup`,
  `airflow-up`, `airflow-down` and `airflow-test`.
- New DAG `minixchange_eod_load`: daily load of orders, trades, symbols and users from Postgres into
  ClickHouse raw tables (`raw_orders`, `raw_trades`, `raw_symbols`, `raw_users`), re-runnable, with a
  `verify` step that compares row counts.
- New DAG `minixchange_intraday_load`: every 15 minutes, loads the interval's orders and trades into the
  same raw tables (re-runnable, with a count check). Code shared with the EOD load moved to
  `airflow/dags/include/loading.py`.
- Read-only Postgres role `airflow_ro` (`airflow/sql/00_airflow_ro_role.sql`).
- Added `README.Setup.MD`, a step-by-step setup guide for a new machine.
- `00_setup_role_db.sql` accepts the database password (`-v pw=...`); the dev default still works.
- Removed references to personal helper scripts and a fixed repo location from the docs, `run.sh`
  and `install.sh`.
- Added `README.Technologies.MD` (all software used, with versions and status) and
  `make versions` to check it against the machine.
- Price trend panel shows the current price (latest trade, with an up/down arrow vs the previous trade);
  stats are now Open, High, Low, Change, Volume, Trades.
- `symbols` now has two name columns: `short_name` (shown on the page) and `full_name`
  (renamed from `company_name`, shown as a tooltip). The Price trend title shows the short name, e.g. `Price trend · F (Ford)`.

## 2026-11-27
- Stocks now come from the `symbols` table (columns: symbol, company_name, sector, active)
  instead of the `SYMBOLS` environment variable.
- Added 11 stocks: banking (JPM, BAC, WFC, GS), automobile (F, GM, TM) and pharma (PFE, JNJ,
  MRK, LLY). Stock tabs are grouped by sector.
- Grafana Symbol filter reads the `symbols` table.
- Trading page: live price-trend chart in a left panel (`/api/trend/{symbol}`), original
  Place order / Order book / Recent trades cards kept.
- Added git, Makefile, README, ROADMAP and this changelog.

## 2026-11-21
- Web app (FastAPI, HTML5, Postgres): accounts, limit orders, matching, order book, JSON API.
- Postgres schema: `users`, `orders`, `trades`; read-only role `grafana_ro`.
- Podman container and `compose.yaml` for the web app.
- Grafana dashboard `minixchange-live` (13 panels) with provisioning and `install.sh`.
