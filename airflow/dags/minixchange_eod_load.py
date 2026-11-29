"""
### MiniXchange end-of-day load: Postgres -> ClickHouse raw tables

Runs once a day for the UTC day that just ended (the data interval) and copies it into the raw
layer of the architecture:

| Table | Source | How it is loaded |
|---|---|---|
| `raw_orders` | orders updated in the day | ReplacingMergeTree on `updated_at`: the newest version of an order wins (query with `FINAL`) |
| `raw_trades` | trades executed in the day | the day's partition is dropped, then reloaded |
| `raw_symbols`, `raw_users` | full tables | replaced in full (users without password hashes) |

Re-running a day gives the same result, so clearing a task or backfilling is safe. The `verify`
task compares row counts between Postgres and ClickHouse and fails the run on a mismatch.

Backfill older days (the DAG does not catch up on its own):
`airflow backfill create --dag-id minixchange_eod_load --from-date 2026-11-21 --to-date 2026-11-28`
"""
import logging
from datetime import timedelta

import pendulum
from airflow.sdk import dag, get_current_context, task
from airflow.timetables.interval import CronDataIntervalTimetable

from include import settings
from include.clickhouse import get_client, run_sql_file
from include.postgres import fetch_batches, scalar

log = logging.getLogger(__name__)
DB = settings.CLICKHOUSE_DATABASE

ORDER_COLS = ["id", "user_id", "symbol", "side", "price", "quantity", "remaining_qty",
              "status", "created_at", "updated_at"]
TRADE_COLS = ["id", "symbol", "price", "quantity", "buy_order_id", "sell_order_id",
              "buyer_id", "seller_id", "executed_at"]
DIMENSIONS = {
    "raw_symbols": ("symbols", ["symbol", "short_name", "full_name", "sector", "active", "created_at"], "symbol"),
    "raw_users": ("users", ["id", "username", "created_at"], "id"),
}

# Postgres compares against these as timestamptz; ClickHouse gets the same instants.
WINDOW_PG = "{col} >= %s::timestamptz AND {col} < %s::timestamptz"
WINDOW_CH = "{col} >= {{s:DateTime64(6, 'UTC')}} AND {col} < {{e:DateTime64(6, 'UTC')}}"


def _window():
    ctx = get_current_context()
    return ctx["data_interval_start"], ctx["data_interval_end"]


def _ch_params(start, end) -> dict:
    return {"s": start.in_tz("UTC").naive(), "e": end.in_tz("UTC").naive()}


def _insert(client, table: str, columns: list[str], batches) -> int:
    total = 0
    for batch in batches:
        client.insert(f"{DB}.{table}", batch, column_names=columns)
        total += len(batch)
    return total


@dag(
    dag_id="minixchange_eod_load",
    # CronDataIntervalTimetable: the run for 2026-11-21 covers [11-21, 11-22) and starts after it ends.
    schedule=CronDataIntervalTimetable("@daily", timezone="UTC"),
    start_date=pendulum.datetime(2026, 11, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["minixchange", "eod"],
    doc_md=__doc__,
)
def minixchange_eod_load():
    @task
    def create_tables() -> None:
        run_sql_file("01_clickhouse_raw.sql")

    @task
    def load_dimensions() -> dict:
        client = get_client()
        counts = {}
        for table, (source, columns, order_by) in DIMENSIONS.items():
            # read first, then replace, so a failed read never leaves the table empty
            rows = [row for batch in fetch_batches(
                f"SELECT {', '.join(columns)} FROM {source} ORDER BY {order_by}") for row in batch]
            client.command(f"TRUNCATE TABLE {DB}.{table}")
            if rows:
                client.insert(f"{DB}.{table}", rows, column_names=columns)
            counts[table] = len(rows)
        log.info("Dimensions loaded: %s", counts)
        return counts

    @task
    def load_orders() -> int:
        start, end = _window()
        query = (f"SELECT {', '.join(ORDER_COLS)} FROM orders WHERE "
                 + WINDOW_PG.format(col="updated_at") + " ORDER BY updated_at, id")
        n = _insert(get_client(), "raw_orders", ORDER_COLS,
                    fetch_batches(query, (start.isoformat(), end.isoformat())))
        log.info("Loaded %d orders updated in [%s, %s)", n, start, end)
        return n

    @task
    def load_trades() -> int:
        start, end = _window()
        if end - start != timedelta(days=1):
            raise ValueError(f"raw_trades is reloaded one day at a time, got {start} to {end}")
        client = get_client()
        client.command(f"ALTER TABLE {DB}.raw_trades DROP PARTITION '{start.in_tz('UTC').format('YYYY-MM-DD')}'")
        query = (f"SELECT {', '.join(TRADE_COLS)} FROM trades WHERE "
                 + WINDOW_PG.format(col="executed_at") + " ORDER BY executed_at, id")
        n = _insert(client, "raw_trades", TRADE_COLS,
                    fetch_batches(query, (start.isoformat(), end.isoformat())))
        log.info("Loaded %d trades executed in [%s, %s)", n, start, end)
        return n

    @task
    def verify() -> dict:
        start, end = _window()
        client = get_client()
        params = _ch_params(start, end)
        pg = (start.isoformat(), end.isoformat())

        pg_trades = scalar("SELECT count(*) FROM trades WHERE " + WINDOW_PG.format(col="executed_at"), pg)
        ch_trades = client.command(
            f"SELECT count() FROM {DB}.raw_trades WHERE " + WINDOW_CH.format(col="executed_at"), parameters=params)
        pg_orders = scalar("SELECT count(*) FROM orders WHERE " + WINDOW_PG.format(col="updated_at"), pg)
        ch_orders = client.command(
            f"SELECT count() FROM {DB}.raw_orders FINAL WHERE " + WINDOW_CH.format(col="updated_at"), parameters=params)

        problems = []
        if ch_trades != pg_trades:
            problems.append(f"trades: Postgres {pg_trades} vs ClickHouse {ch_trades}")
        # An order updated again after this window is superseded in ClickHouse only once a later
        # run loads it, so ClickHouse may hold extra rows here, but never fewer.
        if ch_orders < pg_orders:
            problems.append(f"orders: Postgres {pg_orders} vs ClickHouse {ch_orders}")
        for table, (source, _, _) in DIMENSIONS.items():
            pg_n, ch_n = scalar(f"SELECT count(*) FROM {source}"), client.command(f"SELECT count() FROM {DB}.{table}")
            if pg_n != ch_n:
                problems.append(f"{table}: Postgres {pg_n} vs ClickHouse {ch_n}")
        if problems:
            raise ValueError("EOD load check failed: " + "; ".join(problems))

        summary = {"window": f"{start} to {end}", "trades": ch_trades, "orders_in_window": ch_orders}
        log.info("EOD load verified: %s", summary)
        if not (ch_trades or ch_orders):
            log.warning("No trades or orders in this window; nothing to compare")
        return summary

    created = create_tables()
    loads = [load_dimensions(), load_orders(), load_trades()]
    created >> loads >> verify()


minixchange_eod_load()
