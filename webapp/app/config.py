import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://minix:minix_dev_pw@localhost:5432/minixchange"
)
SESSION_SECRET = os.environ.get("SESSION_SECRET", "dev-only-secret")
SCHEMA_FILE = BASE_DIR / "sql" / "01_schema.sql"
