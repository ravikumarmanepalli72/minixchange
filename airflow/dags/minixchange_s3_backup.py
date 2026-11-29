"""
### MiniXchange daily backup: Postgres -> Parquet and a full dump in S3

Runs once a day for the UTC day that just ended (the data interval) and writes to the bucket
`S3_BUCKET` (local RustFS or AWS S3, see airflow/.env):

| Object | Content |
|---|---|
| `backups/parquet/orders/dt=<day>/orders.parquet` | orders updated in the day |
| `backups/parquet/trades/dt=<day>/trades.parquet` | trades executed in the day |
| `backups/parquet/symbols/dt=<day>/symbols.parquet`, `.../users/...` | full tables as of the run (users without password hashes) |
| `backups/postgres/dt=<day>/minixchange.dump` | `pg_dump` custom format of the whole database (**includes password hashes**) |

Re-running a day overwrites its objects, so clearing a task or backfilling is safe. The bucket is
created on the first run, and everything under `backups/` expires after `S3_RETENTION_DAYS` days.
The `verify` task re-reads every Parquet file and compares its row count with Postgres, and checks
that the dump can be listed with `pg_restore`.

Restore a day: `pg_restore -d <database> minixchange.dump` after downloading it, or read the Parquet
files with ClickHouse's `s3()` function, DuckDB or pandas.
"""
import logging
import os
import subprocess
import tempfile
from datetime import timedelta
from pathlib import Path

import pendulum
import pyarrow as pa
import pyarrow.parquet as pq
from airflow.sdk import dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from include import s3, settings
from include.loading import DIMENSIONS, ORDER_COLS, TRADE_COLS, WINDOW_PG, window
from include.postgres import fetch_batches, scalar

log = logging.getLogger(__name__)
PREFIX = "backups/"

TS = pa.timestamp("us", tz="UTC")
PRICE = pa.decimal128(18, 4)
SCHEMAS = {
    "orders": pa.schema([("id", pa.int64()), ("user_id", pa.int64()), ("symbol", pa.string()),
                         ("side", pa.string()), ("price", PRICE), ("quantity", pa.int32()),
                         ("remaining_qty", pa.int32()), ("status", pa.string()),
                         ("created_at", TS), ("updated_at", TS)]),
    "trades": pa.schema([("id", pa.int64()), ("symbol", pa.string()), ("price", PRICE),
                         ("quantity", pa.int32()), ("buy_order_id", pa.int64()),
                         ("sell_order_id", pa.int64()), ("buyer_id", pa.int64()),
                         ("seller_id", pa.int64()), ("executed_at", TS)]),
    "symbols": pa.schema([("symbol", pa.string()), ("short_name", pa.string()),
                          ("full_name", pa.string()), ("sector", pa.string()),
                          ("active", pa.bool_()), ("created_at", TS)]),
    "users": pa.schema([("id", pa.int64()), ("username", pa.string()), ("created_at", TS)]),
}


def _day() -> str:
    return window()[0].in_tz("UTC").format("YYYY-MM-DD")


def _upload(path: Path, key: str) -> None:
    s3.get_client().upload_file(str(path), settings.S3_BUCKET, key)
    log.info("Uploaded s3://%s/%s (%d bytes)", settings.S3_BUCKET, key, path.stat().st_size)


def _export_parquet(table: str, query: str, params: tuple = ()) -> dict:
    """Stream a query into one Parquet file and upload it. An empty result still writes the schema."""
    schema, key = SCHEMAS[table], f"{PREFIX}parquet/{table}/dt={_day()}/{table}.parquet"
    rows = 0
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"{table}.parquet"
        with pq.ParquetWriter(path, schema, compression="zstd") as writer:
            for batch in fetch_batches(query, params):
                columns = [pa.array(col, type=field.type) for col, field in zip(zip(*batch), schema)]
                writer.write_table(pa.Table.from_arrays(columns, schema=schema))
                rows += len(batch)
        _upload(path, key)
    return {"key": key, "rows": rows}


@dag(
    dag_id="minixchange_s3_backup",
    schedule=CronDataIntervalTimetable("@daily", timezone="UTC"),
    start_date=pendulum.datetime(2026, 11, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["minixchange", "backup", "s3"],
    doc_md=__doc__,
)
def minixchange_s3_backup():
    @task
    def prepare_bucket() -> None:
        s3.ensure_bucket(PREFIX, settings.S3_RETENTION_DAYS)

    @task
    def backup_orders() -> dict:
        start, end = window()
        query = (f"SELECT {', '.join(ORDER_COLS)} FROM orders WHERE "
                 + WINDOW_PG.format(col="updated_at") + " ORDER BY updated_at, id")
        return _export_parquet("orders", query, (start.isoformat(), end.isoformat()))

    @task
    def backup_trades() -> dict:
        start, end = window()
        query = (f"SELECT {', '.join(TRADE_COLS)} FROM trades WHERE "
                 + WINDOW_PG.format(col="executed_at") + " ORDER BY executed_at, id")
        return _export_parquet("trades", query, (start.isoformat(), end.isoformat()))

    @task
    def backup_dimensions() -> list[dict]:
        return [_export_parquet(source, f"SELECT {', '.join(columns)} FROM {source} ORDER BY {order_by}")
                for source, columns, order_by in DIMENSIONS.values()]

    @task
    def dump_postgres() -> dict:
        key = f"{PREFIX}postgres/dt={_day()}/minixchange.dump"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "minixchange.dump"
            subprocess.run(
                ["pg_dump", "--format=custom", "--no-password", "--file", str(path),
                 "--host", settings.POSTGRES_HOST, "--port", str(settings.POSTGRES_PORT),
                 "--username", settings.POSTGRES_USER, settings.POSTGRES_DB],
                check=True, env={**os.environ, "PGPASSWORD": settings.POSTGRES_PASSWORD})
            _upload(path, key)
            return {"key": key, "bytes": path.stat().st_size}

    @task
    def verify(orders: dict, trades: dict, dimensions: list[dict], dump: dict) -> dict:
        start, end = window()
        pg = (start.isoformat(), end.isoformat())
        expected = {
            orders["key"]: scalar("SELECT count(*) FROM orders WHERE " + WINDOW_PG.format(col="updated_at"), pg),
            trades["key"]: scalar("SELECT count(*) FROM trades WHERE " + WINDOW_PG.format(col="executed_at"), pg),
        }
        for source, item in zip(DIMENSIONS.values(), dimensions):
            expected[item["key"]] = scalar(f"SELECT count(*) FROM {source[0]}")

        client, bucket, problems = s3.get_client(), settings.S3_BUCKET, []
        with tempfile.TemporaryDirectory() as tmp:
            for key, want in expected.items():
                local = Path(tmp) / Path(key).name
                client.download_file(bucket, key, str(local))
                got = pq.ParquetFile(local).metadata.num_rows
                if got != want:
                    problems.append(f"{key}: Postgres {want} vs S3 {got}")
            local = Path(tmp) / "minixchange.dump"
            client.download_file(bucket, dump["key"], str(local))
            listing = subprocess.run(["pg_restore", "--list", str(local)], capture_output=True, text=True)
            if listing.returncode or "TABLE DATA" not in listing.stdout:
                problems.append(f"{dump['key']}: pg_restore cannot read the dump: {listing.stderr.strip()}")
        if problems:
            raise ValueError("Backup check failed: " + "; ".join(problems))

        summary = {"day": _day(), "rows": {Path(k).name: v for k, v in expected.items()},
                   "dump_bytes": dump["bytes"]}
        log.info("Backup verified: %s", summary)
        return summary

    ready = prepare_bucket()
    orders, trades, dimensions, dump = backup_orders(), backup_trades(), backup_dimensions(), dump_postgres()
    ready >> [orders, trades, dimensions, dump]
    verify(orders, trades, dimensions, dump)


minixchange_s3_backup()
