"""Run raw SQL inside an Alembic migration.

The SQL files contain several statements, DO blocks and $$-quoted functions. They are sent
through the psycopg cursor without parameters, which uses PostgreSQL's simple query protocol
and so accepts many statements at once. Going through SQLAlchemy's text() would treat any
`:word` as a bind parameter.
"""

from pathlib import Path

from alembic import op

SQL_DIR = Path(__file__).parent / "sql"


def run_sql(sql: str) -> None:
    dbapi_connection = op.get_bind().connection.dbapi_connection
    with dbapi_connection.cursor() as cursor:
        cursor.execute(sql)


def run_sql_file(name: str) -> None:
    run_sql((SQL_DIR / name).read_text(encoding="utf-8"))
