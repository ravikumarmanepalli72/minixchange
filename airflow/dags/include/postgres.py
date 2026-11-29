"""Read-only access to the MiniXchange Postgres database."""
from contextlib import contextmanager

import psycopg
from psycopg.rows import tuple_row

from include import settings


@contextmanager
def connect():
    conn = psycopg.connect(
        host=settings.POSTGRES_HOST,
        port=settings.POSTGRES_PORT,
        dbname=settings.POSTGRES_DB,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        row_factory=tuple_row,
        options="-c timezone=UTC -c default_transaction_read_only=on",
    )
    try:
        yield conn
    finally:
        conn.close()


def fetch_batches(query: str, params: tuple = (), size: int = 10_000):
    """Yield lists of rows. A named (server-side) cursor keeps memory flat for large days."""
    with connect() as conn, conn.cursor(name="eod_extract") as cur:
        cur.execute(query, params)
        while batch := cur.fetchmany(size):
            yield batch


def scalar(query: str, params: tuple = ()):
    with connect() as conn:
        return conn.execute(query, params).fetchone()[0]
