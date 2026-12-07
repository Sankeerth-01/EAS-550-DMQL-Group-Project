"""Configuration rules and error handling. No database is needed."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.config import ConfigError, Settings
from app.main import create_app, get_db

URL = "postgresql://analytics_reader:canary-password@db.example.internal:5432/olist"


def test_tls_is_required_unless_changed():
    assert Settings.from_env({"APP_DATABASE_URL": URL}).ssl_mode == "require"


def test_ssl_mode_can_be_relaxed_for_local_use_only_by_setting_it():
    assert Settings.from_env({"APP_DATABASE_URL": URL, "DB_SSLMODE": "disable"}).ssl_mode == "disable"


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"APP_DATABASE_URL": "  "},
        {"APP_DATABASE_URL": URL, "DB_SSLMODE": "maybe"},
        {"APP_DATABASE_URL": URL, "DB_POOL_MAX": "0"},
        {"APP_DATABASE_URL": URL, "DB_POOL_MAX": "lots"},
        {"APP_DATABASE_URL": URL, "STATEMENT_TIMEOUT_MS": "5"},
        {"APP_DATABASE_URL": URL, "DATABASE_URL": URL},
    ],
)
def test_bad_settings_fail_fast_without_repeating_values(env):
    with pytest.raises(ConfigError) as error:
        Settings.from_env(env)
    assert "canary-password" not in str(error.value)


def test_the_connection_string_is_not_in_repr():
    assert "canary-password" not in repr(Settings.from_env({"APP_DATABASE_URL": URL}))


def _client_failing_with(exc):
    class Failing:
        def fetch_all(self, query, params=None):
            raise exc

    app = create_app(Settings(database_url=URL))
    app.dependency_overrides[get_db] = Failing
    return TestClient(app, raise_server_exceptions=False)


def test_query_timeout_is_a_504():
    response = _client_failing_with(psycopg.errors.QueryCanceled("canceling statement")).get(
        "/sales/top-categories"
    )
    assert response.status_code == 504
    assert response.json()["error"] == "query_timeout"


def test_database_outage_is_a_503_that_names_no_host():
    exc = psycopg.OperationalError('connection to server at "10.9.8.7", port 5432 failed: refused')
    response = _client_failing_with(exc).get("/freight/by-seller-state")
    assert response.status_code == 503
    assert response.json()["error"] == "database_unavailable"
    assert "10.9.8.7" not in response.text


def test_unexpected_error_is_a_generic_500_without_trace():
    response = _client_failing_with(RuntimeError("canary-secret in /srv/app/queries.py")).get(
        "/sales/monthly-trend"
    )
    assert response.status_code == 500
    body = response.json()
    assert body["error"] == "internal_error"
    assert body["request_id"] == response.headers["X-Request-ID"]
    assert "canary-secret" not in response.text and "Traceback" not in response.text


def test_unreachable_database_is_a_503_and_leaks_nothing():
    settings = Settings(
        database_url="postgresql://analytics_reader:canary-password@127.0.0.1:1/olist",
        ssl_mode="disable",
        pool_timeout_s=1.0,
        connect_timeout_s=1,
    )
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        assert client.get("/health").status_code == 200  # the service itself is up
        response = client.get("/sales/top-categories")
    assert response.status_code == 503
    assert response.json()["error"] == "database_unavailable"
    for leaked in ("canary-password", "127.0.0.1", "Traceback"):
        assert leaked not in response.text
