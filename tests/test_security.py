"""What the API's database role can and cannot do, and how values reach SQL."""

import os

import psycopg
import pytest

from app.config import Settings
from app.database import Database

MARTS = ["fct_order_items", "dim_customers", "dim_products", "dim_sellers", "dim_date"]


def test_the_role_is_not_privileged(reader):
    role = reader.execute(
        """SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls
           FROM pg_roles WHERE rolname = CURRENT_USER"""
    ).fetchone()
    assert not any(role.values())
    assert reader.execute("SHOW default_transaction_read_only").fetchone()[
        "default_transaction_read_only"
    ] == "on"
    assert reader.execute("SHOW statement_timeout").fetchone()["statement_timeout"] == "5s"


@pytest.mark.parametrize("table", MARTS)
def test_the_role_may_only_select_the_five_marts(reader, table):
    privileges = reader.execute(
        """SELECT
               HAS_TABLE_PRIVILEGE(CURRENT_USER, %(t)s, 'SELECT') AS can_select,
               HAS_TABLE_PRIVILEGE(CURRENT_USER, %(t)s, 'INSERT') AS can_insert,
               HAS_TABLE_PRIVILEGE(CURRENT_USER, %(t)s, 'UPDATE') AS can_update,
               HAS_TABLE_PRIVILEGE(CURRENT_USER, %(t)s, 'DELETE') AS can_delete,
               HAS_TABLE_PRIVILEGE(CURRENT_USER, %(t)s, 'TRUNCATE') AS can_truncate""",
        {"t": f"analytics.{table}"},
    ).fetchone()
    assert privileges == {
        "can_select": True, "can_insert": False, "can_update": False,
        "can_delete": False, "can_truncate": False,
    }


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM public.orders",
        "SELECT * FROM public.order_items",
        "SELECT * FROM public.customers",
        "SELECT * FROM analytics.stg_orders",
    ],
)
def test_source_tables_and_staging_views_are_unreadable(reader, statement):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        reader.execute(statement)


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO analytics.dim_sellers (seller_id, seller_city, seller_state) VALUES ('x', 'y', 'SP')",
        "UPDATE analytics.fct_order_items SET price = 0",
        "DELETE FROM analytics.dim_date",
        "TRUNCATE analytics.dim_products",
        "DROP TABLE analytics.dim_customers",
        "CREATE TABLE analytics.scratch (a integer)",
        "CREATE TABLE public.scratch (a integer)",
    ],
)
def test_the_role_cannot_change_data_or_structure(reader, statement):
    with pytest.raises(psycopg.errors.Error):
        reader.execute(statement)


def test_turning_read_only_off_does_not_grant_write_access(reader):
    # The session default can be overridden by the session itself; the grants cannot.
    reader.execute("SET default_transaction_read_only = off")
    try:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            reader.execute("UPDATE analytics.dim_sellers SET seller_state = 'XX'")
    finally:
        reader.execute("RESET default_transaction_read_only")


def test_values_are_bound_as_data_never_as_sql(reader_url, owner):
    db = Database(Settings.from_env())
    db.open()
    try:
        attack = "x' OR '1'='1'; DROP TABLE analytics.dim_sellers; --"
        rows = db.fetch_all(
            "SELECT seller_id FROM analytics.dim_sellers WHERE seller_id = %(seller)s",
            {"seller": attack},
        )
        assert rows == []
    finally:
        db.close()
    assert owner.execute("SELECT COUNT(*) AS n FROM analytics.dim_sellers").fetchone()["n"] > 0


def test_statement_timeout_stops_a_long_query(reader_url):
    settings = Settings(
        database_url=reader_url,
        ssl_mode=os.environ.get("DB_SSLMODE", "require"),
        statement_timeout_ms=200,
    )
    db = Database(settings)
    db.open()
    try:
        with pytest.raises(psycopg.errors.QueryCanceled):
            db.fetch_all("SELECT pg_sleep(3)")
    finally:
        db.close()


def test_every_query_runs_in_a_read_only_transaction(reader_url):
    db = Database(
        Settings(database_url=reader_url, ssl_mode=os.environ.get("DB_SSLMODE", "require"))
    )
    db.open()
    try:
        row = db.fetch_all("SELECT current_setting('transaction_read_only') AS read_only")[0]
        assert row["read_only"] == "on"
    finally:
        db.close()
