"""Negative tests for the disposable Phase 2B PostgreSQL proof guard."""

import pytest

from ops_backup_postgres_guard import (
    TELEGRAM_FALSE_FLAGS,
    UnsafeBackupTestDatabaseError,
    assert_safe_backup_test_database,
)


def _safe_env() -> dict[str, str]:
    env = {
        "APP_ENV": "test",
        "OPS_BACKUP_POSTGRES_TEST": "1",
        "DATABASE_URL": (
            "postgresql+psycopg://viralinmas_ops_backup:pw@127.0.0.1:55447/"
            "viralinmas_ops_backup_test"
        ),
        "OPS_RESTORE_DATABASE_URL": (
            "postgresql+psycopg://viralinmas_ops_restore:pw@127.0.0.1:55448/"
            "viralinmas_ops_restore_test"
        ),
    }
    env.update({name: "false" for name in TELEGRAM_FALSE_FLAGS})
    return env


def test_exact_disposable_identities_pass():
    assert_safe_backup_test_database(env=_safe_env())


@pytest.mark.parametrize("app_env", ["production", "staging", "development", ""])
def test_non_test_environment_is_refused(app_env):
    env = _safe_env()
    env["APP_ENV"] = app_env
    with pytest.raises(UnsafeBackupTestDatabaseError, match="APP_ENV"):
        assert_safe_backup_test_database(env=env)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://viralinmas_ops_backup:pw@db.internal:55447/viralinmas_ops_backup_test",
        "postgresql://viralinmas_ops_backup:pw@127.0.0.1:5432/viralinmas_ops_backup_test",
        "postgresql://viralinmas_ops_backup:pw@127.0.0.1:55447/viralinmas_prod",
        "postgresql://wrong:pw@127.0.0.1:55447/viralinmas_ops_backup_test",
    ],
)
def test_wrong_backup_source_identity_is_refused(url):
    env = _safe_env()
    env["DATABASE_URL"] = url
    with pytest.raises(UnsafeBackupTestDatabaseError):
        assert_safe_backup_test_database(env=env)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://viralinmas_ops_restore:pw@db.internal:55448/viralinmas_ops_restore_test",
        "postgresql://viralinmas_ops_restore:pw@127.0.0.1:55447/viralinmas_ops_restore_test",
        "postgresql://viralinmas_ops_restore:pw@127.0.0.1:55448/viralinmas_prod",
        "postgresql://wrong:pw@127.0.0.1:55448/viralinmas_ops_restore_test",
    ],
)
def test_wrong_restore_target_identity_is_refused(url):
    env = _safe_env()
    env["OPS_RESTORE_DATABASE_URL"] = url
    with pytest.raises(UnsafeBackupTestDatabaseError):
        assert_safe_backup_test_database(env=env)


def test_missing_telegram_false_gate_is_refused():
    env = _safe_env()
    env.pop(TELEGRAM_FALSE_FLAGS[0])
    with pytest.raises(UnsafeBackupTestDatabaseError, match=TELEGRAM_FALSE_FLAGS[0]):
        assert_safe_backup_test_database(env=env)


def test_missing_explicit_test_marker_is_refused():
    env = _safe_env()
    env.pop("OPS_BACKUP_POSTGRES_TEST")
    with pytest.raises(UnsafeBackupTestDatabaseError, match="OPS_BACKUP_POSTGRES_TEST"):
        assert_safe_backup_test_database(env=env)
