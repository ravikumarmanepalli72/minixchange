from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import DATABASE_URL, SCHEMA_FILE

pool = ConnectionPool(
    DATABASE_URL,
    min_size=1,
    max_size=10,
    kwargs={"row_factory": dict_row},
    open=False,
)


def get_symbols() -> list[dict]:
    """Active, tradable stocks from the symbols table."""
    with pool.connection() as conn:
        return conn.execute(
            "SELECT symbol, short_name, full_name, sector FROM symbols WHERE active ORDER BY symbol"
        ).fetchall()


def symbol_codes() -> list[str]:
    return [s["symbol"] for s in get_symbols()]


def init_schema() -> None:
    with pool.connection() as conn:
        conn.execute(SCHEMA_FILE.read_text())
