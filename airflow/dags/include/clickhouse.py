"""ClickHouse helpers: a client factory and a runner for the .sql files in sql/."""
import logging
import re
from string import Template

import clickhouse_connect

from include import settings

log = logging.getLogger(__name__)


def get_client(**kwargs):
    return clickhouse_connect.get_client(
        host=settings.CLICKHOUSE_HOST,
        port=settings.CLICKHOUSE_PORT,
        username=settings.CLICKHOUSE_USER,
        password=settings.CLICKHOUSE_PASSWORD,
        **kwargs,
    )


def render_sql(name: str) -> str:
    """Read sql/<name> and fill ${VAR} placeholders from the upper-case names in settings."""
    values = {k: str(v) for k, v in vars(settings).items() if k.isupper()}
    return Template((settings.SQL_DIR / name).read_text()).safe_substitute(values)


def split_statements(sql: str) -> list[str]:
    """Split a script on semicolons that end a line, dropping comment-only chunks."""
    statements = []
    for chunk in re.split(r";\s*\n", sql + "\n"):
        body = "\n".join(line for line in chunk.splitlines() if not line.strip().startswith("--")).strip()
        if body:
            statements.append(chunk.strip().rstrip(";"))
    return statements


def run_sql_file(name: str) -> None:
    client = get_client()
    for statement in split_statements(render_sql(name)):
        first = next(l for l in statement.splitlines() if l.strip() and not l.strip().startswith("--"))
        log.info("ClickHouse: %s", first.strip())
        client.command(statement)
