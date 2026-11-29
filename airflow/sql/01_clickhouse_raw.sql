-- Raw layer in ClickHouse, filled by the minixchange_eod_load DAG. Safe to run repeatedly.
-- ${CLICKHOUSE_DATABASE} comes from airflow/.env.

CREATE DATABASE IF NOT EXISTS ${CLICKHOUSE_DATABASE};

-- One row per order id: the newest version (largest updated_at) wins. Query with FINAL.
CREATE TABLE IF NOT EXISTS ${CLICKHOUSE_DATABASE}.raw_orders
(
    id             UInt64,
    user_id        UInt64,
    symbol         LowCardinality(String),
    side           LowCardinality(String),
    price          Decimal(18, 4),
    quantity       Int32,
    remaining_qty  Int32,
    status         LowCardinality(String),
    created_at     DateTime64(6, 'UTC'),
    updated_at     DateTime64(6, 'UTC'),
    _loaded_at     DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(updated_at)
PARTITION BY toYYYYMM(created_at)
ORDER BY id;

-- Trades never change, so each day is reloaded by dropping its partition first.
CREATE TABLE IF NOT EXISTS ${CLICKHOUSE_DATABASE}.raw_trades
(
    id             UInt64,
    symbol         LowCardinality(String),
    price          Decimal(18, 4),
    quantity       Int32,
    buy_order_id   UInt64,
    sell_order_id  UInt64,
    buyer_id       UInt64,
    seller_id      UInt64,
    executed_at    DateTime64(6, 'UTC'),
    _loaded_at     DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toDate(executed_at)
ORDER BY (symbol, executed_at, id);

-- Small dimensions, replaced in full on every run.
CREATE TABLE IF NOT EXISTS ${CLICKHOUSE_DATABASE}.raw_symbols
(
    symbol      String,
    short_name  String,
    full_name   String,
    sector      LowCardinality(String),
    active      UInt8,
    created_at  DateTime64(6, 'UTC'),
    _loaded_at  DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY symbol;

CREATE TABLE IF NOT EXISTS ${CLICKHOUSE_DATABASE}.raw_users
(
    id          UInt64,
    username    String,
    created_at  DateTime64(6, 'UTC'),
    _loaded_at  DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY id;
