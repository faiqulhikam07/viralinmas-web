"""Fail-closed safety guard for B11 PostgreSQL integration tests.

Contract (B11 local disposable PostgreSQL)
------------------------------------------

    APP_ENV      : exactly "test"
     driver      : postgresql / postgresql+psycopg
    host         : ``localhost`` or ``127.0.0.1``
    port         : 55443   (see below)
    database     : viralinmas_b11_test
    user         : viralinmas_b11
    TELEGRAM_*   : every execution flag explicitly false

Why the port is part of the contract
------------------------------------

The first B11 guard checked host, database and user but accepted *any*
port. A test run could therefore point at a native PostgreSQL on the
default 5432 (or any other server) and still satisfy every check, while
the assumed identity silently differed from the proven one.

The port is now pinned. An unstated port is REJECTED: relying on the
driver default means the identity was assumed rather than stated.

``B11_POSTGRES_TEST_PORT`` may state the expected port explicitly. When
it is absent the contract default (55443) applies. Any other value is a
deliberate operator statement and is honoured exactly - so the guard
still rejects a URL whose port does not equal the stated expectation.

Nothing in this module opens a connection and nothing in it can be
weakened from the calling test module: it either returns a verified,
explicitly enumerated identity or raises ``UnsafeB11TestDatabaseError``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

from sqlalchemy.engine import URL, make_url


# =====================================================
# CONSTANTS
# =====================================================

TEST_ENV_VALUE = "test"

TEST_FLAG_NAME = "B11_POSTGRES_TEST"

#: Optional explicit statement of the expected test port.
TEST_PORT_ENV = "B11_POSTGRES_TEST_PORT"

#: Part of the contract: the dedicated disposable B11 PostgreSQL port.
DEFAULT_TEST_PORT = 55443

EXPECTED_HOSTS = frozenset({"localhost", "127.0.0.1"})

EXPECTED_DATABASE = "viralinmas_b11_test"

EXPECTED_USER = "viralinmas_b11"

#: Every Telegram execution flag must be explicitly off.
TELEGRAM_FALSE_FLAGS = (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
)

FALSE_VALUES = frozenset({"0", "false", "no", "off"})


class UnsafeB11TestDatabaseError(RuntimeError):
    """Raised when the environment is not the dedicated B11 test database."""


# =====================================================
# ENVIRONMENT HELPERS
# =====================================================


def _environment(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def expected_test_port(env: Mapping[str, str] | None = None) -> int:
    """The port the contract requires.

    Defaults to :data:`DEFAULT_TEST_PORT`; ``B11_POSTGRES_TEST_PORT``
    states it explicitly when an operator needs a different disposable
    port. A blank or non-integer statement is refused rather than
    ignored, so a typo cannot silently fall back to the default.
    """
    raw = _environment(env).get(TEST_PORT_ENV)

    if raw is None:
        return DEFAULT_TEST_PORT

    text = str(raw).strip()

    if not text:
        raise UnsafeB11TestDatabaseError(
            f"{TEST_PORT_ENV} kosong; port test B11 harus "
            "dinyatakan eksplisit, bukan diasumsikan."
        )

    try:
        return int(text)
    except ValueError as exc:
        raise UnsafeB11TestDatabaseError(
            f"{TEST_PORT_ENV}={raw!r} bukan integer."
        ) from exc


# =====================================================
# IDENTITY
# =====================================================


@dataclass(frozen=True)
class B11TestIdentity:
    """Verified B11 test database identity. Never contains a password."""

    driver: str
    host: str
    port: int
    database: str
    user: str

    def describe(self) -> str:
        return "\n".join(
            [
                "B11 TEST DATABASE IDENTITY",
                f"  driver   : {self.driver}",
                f"  host     : {self.host}",
                f"  port     : {self.port}",
                f"  database : {self.database}",
                f"  user     : {self.user}",
                "  password : <redacted>",
            ]
        )


def database_identity_errors(
    *,
    database_url: str,
    app_env: str | None,
    env: Mapping[str, str] | None = None,
) -> list[str]:
    """Every identity violation for ``database_url``.

    Returns a list of human readable errors; an empty list means the
    URL satisfies the whole contract, including the pinned port.
    """
    environment = _environment(env)
    errors: list[str] = []

    if app_env != TEST_ENV_VALUE:
        errors.append("APP_ENV must be exactly 'test'.")

    try:
        url: URL = make_url(database_url)
    except Exception:
        return errors + ["DATABASE_URL is not a valid URL."]

    if not str(url.drivername or "").startswith("postgresql"):
        errors.append("DATABASE_URL dialect must be PostgreSQL.")

    if url.host not in EXPECTED_HOSTS:
        errors.append(
            "DATABASE_URL host must be localhost or 127.0.0.1."
        )

    expected_port = expected_test_port(environment)

    if url.port is None:
        errors.append(
            "DATABASE_URL must state the test port explicitly "
            f"({expected_port}); the driver default is not accepted."
        )
    elif url.port != expected_port:
        errors.append(
            f"DATABASE_URL port must be exactly {expected_port}, "
            f"got {url.port}."
        )

    if url.database != EXPECTED_DATABASE:
        errors.append(
            f"DATABASE_URL database must be {EXPECTED_DATABASE}."
        )

    if url.username != EXPECTED_USER:
        errors.append(
            f"DATABASE_URL username must be exactly {EXPECTED_USER}."
        )

    for flag in TELEGRAM_FALSE_FLAGS:
        value = environment.get(flag)
        if value is None or value.strip().lower() not in FALSE_VALUES:
            errors.append(f"{flag} must be explicitly false.")

    return errors


def assert_safe_b11_test_database(
    *,
    database_url: str | None = None,
    app_env: str | None = None,
    env: Mapping[str, str] | None = None,
) -> B11TestIdentity:
    """Fail closed unless this is the dedicated B11 test database.

    Call this at module import time, BEFORE any test opens a
    connection, so an unsafe environment aborts collection instead of
    touching an unintended server.
    """
    environment = _environment(env)

    resolved_url = (
        database_url
        if database_url is not None
        else environment.get("DATABASE_URL", "")
    )

    resolved_env = (
        app_env
        if app_env is not None
        else environment.get("APP_ENV")
    )

    errors = database_identity_errors(
        database_url=resolved_url,
        app_env=resolved_env,
        env=environment,
    )

    if errors:
        raise UnsafeB11TestDatabaseError(
            "Unsafe B11 PostgreSQL test environment:\n- "
            + "\n- ".join(errors)
        )

    url = make_url(resolved_url)

    return B11TestIdentity(
        driver=str(url.drivername),
        host=str(url.host),
        port=int(url.port),
        database=str(url.database),
        user=str(url.username),
    )
