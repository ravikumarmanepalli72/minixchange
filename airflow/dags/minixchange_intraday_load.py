"""
### MiniXchange intraday load: Postgres -> ClickHouse every 15 minutes

Copies the orders and trades of the last 15-minute data interval into the same raw tables the
end-of-day DAG fills (`raw_orders`, `raw_trades`), so ClickHouse is at most about 15 minutes behind.

| Table | How the interval is loaded |
|---|---|
| `raw_orders` | orders updated in the interval are inserted; ReplacingMergeTree keeps the newest version (query with `FINAL`) |
| `raw_trades` | the interval's rows are deleted, then reloaded |

Re-running an interval gives the same result. Symbols and users are not touched here: they are
replaced in full by `minixchange_eod_load`, which also reloads the whole day and so corrects
anything this DAG missed (for example a row committed just after its interval closed).

The `verify` task compares trade counts, and order counts (ClickHouse may hold more, never fewer),
between Postgres and ClickHouse for the interval.

Backfill a range (the DAG does not catch up on its own):
`airflow backfill create --dag-id minixchange_intraday_load --from-date 2026-11-29T00:00:00 --to-date 2026-11-29T06:00:00`
"""
import logging
from datetime import timedelta

import pendulum
from airflow.sdk import dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from include.clickhouse import get_client, run_sql_file
from include.loading import (DB, ORDER_COLS, TRADE_COLS, WINDOW_CH, WINDOW_PG, ch_params,
                             insert_batches, window)
from include.postgres import fetch_batches, scalar

log = logging.getLogger(__name__)


@dag(
    dag_id="minixchange_intraday_load",
    # The run for [10:00, 10:15) starts at 10:15, once the interval has ended.
    schedule=CronDataIntervalTimetable("*/15 * * * *", timezone="UTC"),
    start_date=pendulum.datetime(2026, 11, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=1)},
    tags=["minixchange", "intraday"],
    doc_md=__doc__,
)
def minixchange_intraday_load():
    @task
    def create_tables() -> None:
        run_sql_file("01_clickhouse_raw.sql")

    @task
    def load_orders() -> int:
        start, end = window()
        query = (f"SELECT {', '.join(ORDER_COLS)} FROM orders WHERE "
                 + WINDOW_PG.format(col="updated_at") + " ORDER BY updated_at, id")
        n = insert_batches(get_client(), "raw_orders", ORDER_COLS,
                           fetch_batches(query, (start.isoformat(), end.isoformat())))
        log.info("Loaded %d orders updated in [%s, %s)", n, start, end)
        return n

    @task
    def load_trades() -> int:
        start, end = window()
        client = get_client()
        # Lightweight delete; a run that fails after the delete is repaired by its retry.
        client.command(f"DELETE FROM {DB}.raw_trades WHERE " + WINDOW_CH.format(col="executed_at"),
                       parameters=ch_params(start, end), settings={"mutations_sync": 2})
        query = (f"SELECT {', '.join(TRADE_COLS)} FROM trades WHERE "
                 + WINDOW_PG.format(col="executed_at") + " ORDER BY executed_at, id")
        n = insert_batches(client, "raw_trades", TRADE_COLS,
                           fetch_batches(query, (start.isoformat(), end.isoformat())))
        log.info("Loaded %d trades executed in [%s, %s)", n, start, end)
        return n

    @task
    def verify() -> dict:
        start, end = window()
        client = get_client()
        params = ch_params(start, end)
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
        # Same rule as the EOD load: a later update supersedes an order in ClickHouse only once it is loaded.
        if ch_orders < pg_orders:
            problems.append(f"orders: Postgres {pg_orders} vs ClickHouse {ch_orders}")
        if problems:
            raise ValueError("Intraday load check failed: " + "; ".join(problems))

        summary = {"window": f"{start} to {end}", "trades": ch_trades, "orders_in_window": ch_orders}
        log.info("Intraday load verified: %s", summary)
        return summary

    created = create_tables()
    loads = [load_orders(), load_trades()]
    created >> loads >> verify()


minixchange_intraday_load()
