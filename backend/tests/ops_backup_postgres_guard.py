"""Fail-closed guard for the Phase 2B backup PostgreSQL proof.

Contract (backup source disposable PostgreSQL):
    APP_ENV      : exactly "test"
    driver       : postgresql / postgresql+psycopg
    host         : 127.0.0.1 / localhost
    port         : 55447 (explicit; driver default rejected)
    database     : viralinmas_ops_backup_test
    user         : viralinmas_ops_backup
    gate         : OPS_BACKUP_POSTGRES_TEST=1
    extra        : OPS_RESTORE_DATABASE_URL must name the dedicated restore
                   instance database viralinmas_ops_restore_test

Same style as ops_postgres_guard.py; the backup suite shares the ops
disposable instance as its backup SOURCE (the migration head is already
proven there) while the restore TARGET is a second dedicated instance
validated inside the test itself.
"""

from __future__ import annotations

import os
from typing import Mapping

from sqlalchemy.engine import make_url


TEST_ENV_VALUE = "test"
TEST_FLAG_NAME = "OPS_BACKUP_POSTGRES_TEST"
TEST_PORT_ENV = "OPS_BACKUP_POSTGRES_TEST_PORT"
DEFAULT_TEST_PORT = 55447

EXPECTED_HOSTS = frozenset({"localhost", "127.0.0.1"})
EXPECTED_DATABASE = "viralinmas_ops_backup_test"
EXPECTED_USER = "viralinmas_ops_backup"
EXPECTED_RESTORE_PORT = 55448
EXPECTED_RESTORE_DATABASE = "viralinmas_ops_restore_test"
EXPECTED_RESTORE_USER = "viralinmas_ops_restore"

TELEGRAM_FALSE_FLAGS = (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
)

FALSE_VALUES = frozenset({"0", "false", "no", "off"})


class UnsafeBackupTestDatabaseError(RuntimeError):
    """Raised when the environment is not the dedicated backup test DB."""


def _environment(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def assert_safe_backup_test_database(
    *,
    database_url: str | None = None,
    app_env: str | None = None,
    env: Mapping[str, str] | None = None,
) -> None:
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

    errors: list[str] = []
    if resolved_env != TEST_ENV_VALUE:
        errors.append("APP_ENV must be exactly 'test'.")
    if environment.get(TEST_FLAG_NAME) != "1":
        errors.append(f"{TEST_FLAG_NAME} must be exactly '1'.")

    try:
        url = make_url(resolved_url)
    except Exception:
        errors.append("DATABASE_URL is not a valid URL.")
    else:
        if not str(url.drivername or "").startswith("postgresql"):
            errors.append("DATABASE_URL dialect must be PostgreSQL.")
        if url.host not in EXPECTED_HOSTS:
            errors.append("DATABASE_URL host must be localhost or 127.0.0.1.")
        expected_port = int(environment.get(TEST_PORT_ENV) or DEFAULT_TEST_PORT)
        if url.port is None:
            errors.append(f"DATABASE_URL must state the port explicitly ({expected_port}).")
        elif url.port != expected_port:
            errors.append(f"DATABASE_URL port must be exactly {expected_port}, got {url.port}.")
        if url.database != EXPECTED_DATABASE:
            errors.append(f"DATABASE_URL database must be {EXPECTED_DATABASE}.")
        if url.username != EXPECTED_USER:
            errors.append(f"DATABASE_URL username must be exactly {EXPECTED_USER}.")

    restore_url = environment.get("OPS_RESTORE_DATABASE_URL", "")
    try:
        restore = make_url(restore_url)
    except Exception:
        errors.append("OPS_RESTORE_DATABASE_URL is not a valid URL.")
    else:
        if not str(restore.drivername or "").startswith("postgresql"):
            errors.append("OPS_RESTORE_DATABASE_URL dialect must be PostgreSQL.")
        if restore.host not in EXPECTED_HOSTS:
            errors.append("OPS_RESTORE_DATABASE_URL host must be localhost or 127.0.0.1.")
        if restore.port != EXPECTED_RESTORE_PORT:
            errors.append(
                f"OPS_RESTORE_DATABASE_URL port must be exactly {EXPECTED_RESTORE_PORT}."
            )
        if restore.database != EXPECTED_RESTORE_DATABASE:
            errors.append(
                f"OPS_RESTORE_DATABASE_URL database must be {EXPECTED_RESTORE_DATABASE}."
            )
        if restore.username != EXPECTED_RESTORE_USER:
            errors.append(
                f"OPS_RESTORE_DATABASE_URL username must be exactly {EXPECTED_RESTORE_USER}."
            )
        if restore.database == EXPECTED_DATABASE and restore.port == DEFAULT_TEST_PORT:
            errors.append("Restore target must be separate from the backup source.")

    for flag in TELEGRAM_FALSE_FLAGS:
        value = environment.get(flag)
        if value is None or value.strip().lower() not in FALSE_VALUES:
            errors.append(f"{flag} must be explicitly false.")

    if errors:
        raise UnsafeBackupTestDatabaseError(
            "Unsafe backup PostgreSQL test environment:\n- " + "\n- ".join(errors)
        )
