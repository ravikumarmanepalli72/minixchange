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

# S3 backups: empty S3_ENDPOINT means AWS S3; set it for an S3-compatible store such as local RustFS.
S3_ENDPOINT = os.getenv("S3_ENDPOINT", "")
S3_BUCKET = os.getenv("S3_BUCKET", "minixchange-backups")
S3_REGION = os.getenv("S3_REGION", "us-east-1")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "")
S3_RETENTION_DAYS = int(os.getenv("S3_RETENTION_DAYS", "30"))
