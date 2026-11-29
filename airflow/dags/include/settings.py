"""Settings for the MiniXchange DAGs, read from airflow/.env."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[2]  # the airflow/ folder
load_dotenv(PROJECT_DIR / ".env")

SQL_DIR = PROJECT_DIR / "sql"

CLICKHOUSE_HOST = os.getenv("CLICKHOUSE_HOST", "localhost")
CLICKHOUSE_PORT = int(os.getenv("CLICKHOUSE_PORT", "8123"))
CLICKHOUSE_USER = os.getenv("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.getenv("CLICKHOUSE_PASSWORD", "")
CLICKHOUSE_DATABASE = os.getenv("CLICKHOUSE_DATABASE", "minixchange")

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")
POSTGRES_DB = os.getenv("POSTGRES_DB", "minixchange")
POSTGRES_USER = os.getenv("POSTGRES_USER", "airflow_ro")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")
