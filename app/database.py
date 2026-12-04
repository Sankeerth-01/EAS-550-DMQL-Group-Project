"""Connection pool and the single function that runs queries.

Every query goes through Database.fetch_all, which
  * takes a connection from a small pool,
  * opens the transaction as READ ONLY,
  * sets a transaction-local statement timeout, and
  * sends the parameters separately from the SQL text (psycopg binds them on
    the server), so a parameter value is never part of the SQL.
These are in addition to the limits on the database role itself.
"""

import logging

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import Settings

log = logging.getLogger("olist_api")


class Database:
    def __init__(self, settings: Settings):
        self._timeout_ms = str(settings.statement_timeout_ms)
        self._pool = ConnectionPool(
            conninfo=settings.database_url,
            kwargs={
                "sslmode": settings.ssl_mode,
                "connect_timeout": settings.connect_timeout_s,
                "application_name": "olist-analytics-api",
                "row_factory": dict_row,
                # No server-side prepared statements: safe behind a connection pooler.
                "prepare_threshold": None,
            },
            min_size=settings.pool_min_size,
            max_size=settings.pool_max_size,
            timeout=settings.pool_timeout_s,
            # Test a connection before handing it out, so one that the host closed
            # while the database was idle is replaced instead of failing a request.
            check=ConnectionPool.check_connection,
            name="olist-api",
            open=False,
        )

    def open(self) -> None:
        # Do not wait for the first connection: the service must start, and answer
        # /health, even while a free-tier database is still waking up.
        self._pool.open(wait=False)

    def close(self) -> None:
        self._pool.close()

    def fetch_all(self, query, params=None) -> list[dict]:
        with self._pool.connection() as conn:
            conn.read_only = True
            with conn.cursor() as cur:
                cur.execute("SELECT set_config('statement_timeout', %s, true)", (self._timeout_ms,))
                cur.execute(query, params)
                return cur.fetchall()
