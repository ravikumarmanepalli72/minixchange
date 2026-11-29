"""Pieces shared by the Postgres -> ClickHouse load DAGs."""
from airflow.sdk import get_current_context

from include import settings

DB = settings.CLICKHOUSE_DATABASE

ORDER_COLS = ["id", "user_id", "symbol", "side", "price", "quantity", "remaining_qty",
              "status", "created_at", "updated_at"]
TRADE_COLS = ["id", "symbol", "price", "quantity", "buy_order_id", "sell_order_id",
              "buyer_id", "seller_id", "executed_at"]

# Small tables copied in full: target table -> (source table, columns, order by). Users never include password hashes.
DIMENSIONS = {
    "raw_symbols": ("symbols", ["symbol", "short_name", "full_name", "sector", "active", "created_at"], "symbol"),
    "raw_users": ("users", ["id", "username", "created_at"], "id"),
}

# Postgres compares against these as timestamptz; ClickHouse gets the same instants.
WINDOW_PG = "{col} >= %s::timestamptz AND {col} < %s::timestamptz"
WINDOW_CH = "{col} >= {{s:DateTime64(6, 'UTC')}} AND {col} < {{e:DateTime64(6, 'UTC')}}"


def window():
    """The data interval of the current run: (start, end)."""
    ctx = get_current_context()
    return ctx["data_interval_start"], ctx["data_interval_end"]


def ch_params(start, end) -> dict:
    return {"s": start.in_tz("UTC").naive(), "e": end.in_tz("UTC").naive()}


def insert_batches(client, table: str, columns: list[str], batches) -> int:
    total = 0
    for batch in batches:
        client.insert(f"{DB}.{table}", batch, column_names=columns)
        total += len(batch)
    return total
