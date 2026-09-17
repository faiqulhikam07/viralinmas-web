"""Fail-closed safety guard for Phase 2A operations PostgreSQL tests.

Contract (operations local disposable PostgreSQL)
-------------------------------------------------

    APP_ENV      : exactly "test"
    driver       : postgresql / postgresql+psycopg
    host         : localhost or 127.0.0.1
    port         : 55446 (explicit; driver default rejected)
    database     : viralinmas_ops_test
    user         : viralinmas_ops
    TELEGRAM_*   : every execution flag explicitly false
    gate         : OPS_POSTGRES_TEST=1

Same fail-closed style as b11_postgres_guard.py: identity is verified or
collection aborts before any connection is opened. Nothing here opens a
connection or stores a password.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

from sqlalchemy.engine import URL, make_url


TEST_ENV_VALUE = "test"
TEST_FLAG_NAME = "OPS_POSTGRES_TEST"
TEST_PORT_ENV = "OPS_POSTGRES_TEST_PORT"
DEFAULT_TEST_PORT = 55446

EXPECTED_HOSTS = frozenset({"localhost", "127.0.0.1"})
EXPECTED_DATABASE = "viralinmas_ops_test"
EXPECTED_USER = "viralinmas_ops"

TELEGRAM_FALSE_FLAGS = (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
)

FALSE_VALUES = frozenset({"0", "false", "no", "off"})


class UnsafeOpsTestDatabaseError(RuntimeError):
    """Raised when the environment is not the dedicated operations test DB."""


def _environment(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def expected_test_port(env: Mapping[str, str] | None = None) -> int:
    raw = _environment(env).get(TEST_PORT_ENV)
    if raw is None:
        return DEFAULT_TEST_PORT
    text = str(raw).strip()
    if not text:
        raise UnsafeOpsTestDatabaseError(
            f"{TEST_PORT_ENV} kosong; port test ops harus eksplisit."
        )
    try:
        return int(text)
    except ValueError as exc:
        raise UnsafeOpsTestDatabaseError(f"{TEST_PORT_ENV}={raw!r} bukan integer.") from exc


@dataclass(frozen=True)
class OpsTestIdentity:
    driver: str
    host: str
    port: int
    database: str
    user: str

    def describe(self) -> str:
        return "\n".join(
            [
                "OPS TEST DATABASE IDENTITY",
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
        errors.append("DATABASE_URL host must be localhost or 127.0.0.1.")

    expected_port = expected_test_port(environment)
    if url.port is None:
        errors.append(
            "DATABASE_URL must state the test port explicitly "
            f"({expected_port}); the driver default is not accepted."
        )
    elif url.port != expected_port:
        errors.append(f"DATABASE_URL port must be exactly {expected_port}, got {url.port}.")

    if url.database != EXPECTED_DATABASE:
        errors.append(f"DATABASE_URL database must be {EXPECTED_DATABASE}.")

    if url.username != EXPECTED_USER:
        errors.append(f"DATABASE_URL username must be exactly {EXPECTED_USER}.")

    for flag in TELEGRAM_FALSE_FLAGS:
        value = environment.get(flag)
        if value is None or value.strip().lower() not in FALSE_VALUES:
            errors.append(f"{flag} must be explicitly false.")

    return errors


def assert_safe_ops_test_database(
    *,
    database_url: str | None = None,
    app_env: str | None = None,
    env: Mapping[str, str] | None = None,
) -> OpsTestIdentity:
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
        raise UnsafeOpsTestDatabaseError(
            "Unsafe operations PostgreSQL test environment:\n- "
            + "\n- ".join(errors)
        )

    url = make_url(resolved_url)
    return OpsTestIdentity(
        driver=str(url.drivername),
        host=str(url.host),
        port=int(url.port),
        database=str(url.database),
        user=str(url.username),
    )
