"""Shared fixtures.

Database tests need two connection strings, as in the deployed system:
  APP_DATABASE_URL  the read-only role the API uses
  DATABASE_URL      the loading user, used only to compute expected values
Without them those tests are skipped, unless REQUIRE_DB_TESTS=1, which makes
a missing database a failure (CI sets it).
"""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.config import Settings
from app.main import create_app, get_db


def _require(name):
    value = os.environ.get(name, "").strip()
    if not value:
        message = f"{name} is not set; start PostgreSQL, build the models and create the role"
        if os.environ.get("REQUIRE_DB_TESTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return value


class StubDb:
    """Stands in for the database in tests that must not reach it."""

    def fetch_all(self, query, params=None):
        raise AssertionError("this test must not reach the database")


@pytest.fixture(scope="session")
def reader_url():
    return _require("APP_DATABASE_URL")


@pytest.fixture(scope="session")
def owner():
    """A connection as the loading user, for expected values and oracles."""
    conn = psycopg.connect(_require("DATABASE_URL"), autocommit=True, row_factory=dict_row)
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def reader():
    """A direct connection as the API's role, for privilege tests."""
    conn = psycopg.connect(
        _require("APP_DATABASE_URL"),
        sslmode=os.environ.get("DB_SSLMODE", "require"),
        autocommit=True,
        row_factory=dict_row,
    )
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def client(reader_url):
    """The application against the real database, started as in production."""
    with TestClient(create_app(Settings.from_env()), raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def offline_client():
    """The application with the database replaced by a stub that fails if touched."""
    app = create_app(Settings(database_url="postgresql://unused@127.0.0.1:1/unused"))
    app.dependency_overrides[get_db] = StubDb
    return TestClient(app, raise_server_exceptions=False)
