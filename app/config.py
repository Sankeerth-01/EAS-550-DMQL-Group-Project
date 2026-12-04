"""Settings for the API, read from environment variables only.

Nothing here has a default for a credential. Error messages name the setting
that is wrong but never repeat its value.
"""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

SSL_MODES = ("disable", "allow", "prefer", "require", "verify-ca", "verify-full")


class ConfigError(RuntimeError):
    """A setting is missing or invalid."""


def _bounded_number(env, name, default, low, high, kind):
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = kind(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a number between {low} and {high}.") from None
    if not low <= value <= high:
        raise ConfigError(f"{name} must be a number between {low} and {high}.")
    return value


@dataclass(frozen=True)
class Settings:
    # The connection string holds the password, so it is kept out of repr().
    database_url: str = field(repr=False)
    ssl_mode: str = "require"
    statement_timeout_ms: int = 5000
    pool_min_size: int = 1
    pool_max_size: int = 5
    pool_timeout_s: float = 10.0
    connect_timeout_s: int = 10

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if env is None else env

        url = env.get("APP_DATABASE_URL", "").strip()
        if not url:
            raise ConfigError(
                "APP_DATABASE_URL is not set. It must hold the connection string of the "
                "read-only role created by db/create_reader_role.sql."
            )
        loader_url = env.get("DATABASE_URL", "").strip()
        if loader_url and loader_url == url:
            raise ConfigError(
                "APP_DATABASE_URL must be the read-only role, not the loading "
                "credential held in DATABASE_URL."
            )

        ssl_mode = env.get("DB_SSLMODE", "require").strip() or "require"
        if ssl_mode not in SSL_MODES:
            raise ConfigError("DB_SSLMODE must be one of: " + ", ".join(SSL_MODES) + ".")

        pool_max = _bounded_number(env, "DB_POOL_MAX", 5, 1, 20, int)
        pool_min = _bounded_number(env, "DB_POOL_MIN", 1, 0, pool_max, int)
        return cls(
            database_url=url,
            ssl_mode=ssl_mode,
            statement_timeout_ms=_bounded_number(env, "STATEMENT_TIMEOUT_MS", 5000, 100, 60000, int),
            pool_min_size=pool_min,
            pool_max_size=pool_max,
            pool_timeout_s=_bounded_number(env, "DB_POOL_TIMEOUT_S", 10.0, 1.0, 60.0, float),
            connect_timeout_s=_bounded_number(env, "DB_CONNECT_TIMEOUT_S", 10, 1, 60, int),
        )
