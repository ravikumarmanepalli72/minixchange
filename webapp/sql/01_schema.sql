-- OLTP schema for MiniXchange. Applied automatically by the web app on startup;
-- safe to re-run.

-- Tradable stocks. The web app and the Grafana symbol filter both read this table.
-- short_name is shown on the trading page; full_name is the legal/company name.
-- Add a stock:  INSERT INTO symbols (symbol, short_name, full_name, sector)
--               VALUES ('NVDA', 'NVIDIA', 'NVIDIA Corporation', 'Technology');
-- Hide one without losing history: UPDATE symbols SET active = false WHERE symbol = 'TSLA';
CREATE TABLE IF NOT EXISTS symbols (
    symbol        TEXT        PRIMARY KEY CHECK (symbol = upper(symbol)),
    short_name    TEXT        NOT NULL,
    full_name     TEXT        NOT NULL,
    sector        TEXT        NOT NULL DEFAULT 'Other',
    active        BOOLEAN     NOT NULL DEFAULT true,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Upgrades for tables created by earlier versions (no-ops on a fresh database).
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = current_schema() AND table_name = 'symbols'
                 AND column_name = 'company_name') THEN
        ALTER TABLE symbols RENAME COLUMN company_name TO full_name;
    END IF;
END $$;
ALTER TABLE symbols ADD COLUMN IF NOT EXISTS sector TEXT NOT NULL DEFAULT 'Other';
ALTER TABLE symbols ADD COLUMN IF NOT EXISTS short_name TEXT;

INSERT INTO symbols (symbol, short_name, full_name, sector) VALUES
    ('AAPL', 'Apple',          'Apple Inc.',                    'Technology'),
    ('MSFT', 'Microsoft',      'Microsoft Corporation',         'Technology'),
    ('GOOG', 'Alphabet',       'Alphabet Inc.',                 'Technology'),
    ('AMZN', 'Amazon',         'Amazon.com, Inc.',              'Consumer'),
    ('TSLA', 'Tesla',          'Tesla, Inc.',                   'Automobile'),
    ('F',    'Ford',           'Ford Motor Company',            'Automobile'),
    ('GM',   'General Motors', 'General Motors Company',        'Automobile'),
    ('TM',   'Toyota',         'Toyota Motor Corporation',      'Automobile'),
    ('JPM',  'JPMorgan',       'JPMorgan Chase & Co.',          'Banking'),
    ('BAC',  'Bank of America','Bank of America Corporation',   'Banking'),
    ('WFC',  'Wells Fargo',    'Wells Fargo & Company',         'Banking'),
    ('GS',   'Goldman Sachs',  'The Goldman Sachs Group, Inc.', 'Banking'),
    ('PFE',  'Pfizer',         'Pfizer Inc.',                   'Pharma'),
    ('JNJ',  'J&J',            'Johnson & Johnson',             'Pharma'),
    ('MRK',  'Merck',          'Merck & Co., Inc.',             'Pharma'),
    ('LLY',  'Eli Lilly',      'Eli Lilly and Company',         'Pharma')
ON CONFLICT (symbol) DO NOTHING;

-- Fill in values on rows created before these columns existed (never overwrites what you set).
UPDATE symbols s SET short_name = v.short_name
FROM (VALUES ('AAPL','Apple'), ('MSFT','Microsoft'), ('GOOG','Alphabet'), ('AMZN','Amazon'),
             ('TSLA','Tesla'), ('F','Ford'), ('GM','General Motors'), ('TM','Toyota'),
             ('JPM','JPMorgan'), ('BAC','Bank of America'), ('WFC','Wells Fargo'),
             ('GS','Goldman Sachs'), ('PFE','Pfizer'), ('JNJ','J&J'), ('MRK','Merck'),
             ('LLY','Eli Lilly')) AS v(symbol, short_name)
WHERE s.symbol = v.symbol AND s.short_name IS NULL;
UPDATE symbols s SET sector = v.sector
FROM (VALUES ('AAPL','Technology'), ('MSFT','Technology'), ('GOOG','Technology'),
             ('AMZN','Consumer'), ('TSLA','Automobile')) AS v(symbol, sector)
WHERE s.symbol = v.symbol AND s.sector = 'Other';
UPDATE symbols SET short_name = symbol WHERE short_name IS NULL;
ALTER TABLE symbols ALTER COLUMN short_name SET NOT NULL;

CREATE TABLE IF NOT EXISTS users (
    id             BIGSERIAL PRIMARY KEY,
    username       TEXT        NOT NULL UNIQUE,
    password_hash  TEXT        NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS orders (
    id             BIGSERIAL PRIMARY KEY,
    user_id        BIGINT        NOT NULL REFERENCES users(id),
    symbol         TEXT          NOT NULL,
    side           TEXT          NOT NULL CHECK (side IN ('BUY', 'SELL')),
    price          NUMERIC(18,4) NOT NULL CHECK (price > 0),
    quantity       INTEGER       NOT NULL CHECK (quantity > 0),
    remaining_qty  INTEGER       NOT NULL CHECK (remaining_qty >= 0),
    status         TEXT          NOT NULL DEFAULT 'OPEN'
                   CHECK (status IN ('OPEN', 'PARTIAL', 'FILLED', 'CANCELLED')),
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- Order book lookups: resting orders for a symbol/side in price-time order.
CREATE INDEX IF NOT EXISTS orders_book_idx
    ON orders (symbol, side, price, created_at)
    WHERE status IN ('OPEN', 'PARTIAL');
CREATE INDEX IF NOT EXISTS orders_user_idx ON orders (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS trades (
    id             BIGSERIAL PRIMARY KEY,
    symbol         TEXT          NOT NULL,
    price          NUMERIC(18,4) NOT NULL,
    quantity       INTEGER       NOT NULL CHECK (quantity > 0),
    buy_order_id   BIGINT        NOT NULL REFERENCES orders(id),
    sell_order_id  BIGINT        NOT NULL REFERENCES orders(id),
    buyer_id       BIGINT        NOT NULL REFERENCES users(id),
    seller_id      BIGINT        NOT NULL REFERENCES users(id),
    executed_at    TIMESTAMPTZ   NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS trades_symbol_idx ON trades (symbol, executed_at DESC);

-- Pre-trade limits read by the Java risk service (riskservice/). One default row (symbol IS NULL)
-- plus optional per-symbol rows; a symbol's row wins over the default.
-- Change a limit:  UPDATE risk_limits SET max_quantity = 5000 WHERE symbol IS NULL;
-- Override one:    INSERT INTO risk_limits (symbol, max_quantity, max_notional, price_band_percent, max_open_orders)
--                  VALUES ('TSLA', 2000, 500000, 5, 20);
CREATE TABLE IF NOT EXISTS risk_limits (
    id                  BIGSERIAL PRIMARY KEY,
    symbol              TEXT REFERENCES symbols(symbol),
    max_quantity        INTEGER       NOT NULL CHECK (max_quantity > 0),
    max_notional        NUMERIC(18,4) NOT NULL CHECK (max_notional > 0),
    price_band_percent  NUMERIC(5,2)  NOT NULL CHECK (price_band_percent > 0 AND price_band_percent <= 100),
    max_open_orders     INTEGER       NOT NULL CHECK (max_open_orders > 0),
    updated_at          TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- At most one default row and one row per symbol.
CREATE UNIQUE INDEX IF NOT EXISTS risk_limits_symbol_uq ON risk_limits ((COALESCE(symbol, '')));

-- Starting values for the demo, meant to be tuned.
INSERT INTO risk_limits (symbol, max_quantity, max_notional, price_band_percent, max_open_orders)
VALUES (NULL, 10000, 1000000, 10.00, 50)
ON CONFLICT ((COALESCE(symbol, ''))) DO NOTHING;
