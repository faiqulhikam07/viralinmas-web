import pytest
from datetime import datetime, timedelta, timezone

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import AdminLoginAttempt, AdminSession, AdminUser, AuditLog
from app.services.auth_service import (
    is_login_rate_limited,
    record_failed_login,
    clear_failed_logins,
    record_successful_login,
    LOGIN_MAX_FAILED_ATTEMPTS,
    LOGIN_LOCKOUT_WINDOW,
)


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (AdminUser, AdminSession, AdminLoginAttempt, AuditLog):
        model.__table__.to_metadata(metadata)
    metadata.create_all(engine)
    session = Session(engine, expire_on_commit=False)
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_login_rate_limit_allows_under_threshold(db_session: Session):
    identifier = "test_ip"
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS - 1):
        record_failed_login(db_session, identifier)

    assert not is_login_rate_limited(db_session, identifier)


def test_login_rate_limit_blocks_at_threshold(db_session: Session):
    identifier = "test_ip"
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS):
        record_failed_login(db_session, identifier)

    assert is_login_rate_limited(db_session, identifier)


def test_login_rate_limit_expires(db_session: Session):
    identifier = "test_ip"
    now = datetime.now(timezone.utc)
    old_time = now - LOGIN_LOCKOUT_WINDOW - timedelta(seconds=1)

    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS):
        attempt = AdminLoginAttempt(
            identifier=identifier,
            attempt_at=old_time,
            success=False,
        )
        db_session.add(attempt)
    db_session.commit()

    assert not is_login_rate_limited(db_session, identifier)


def test_clear_failed_logins(db_session: Session):
    identifier = "test_ip"
    record_failed_login(db_session, identifier)
    clear_failed_logins(db_session, identifier)

    assert not is_login_rate_limited(db_session, identifier)


def test_login_rate_limit_normalizes_username(db_session: Session):
    record_failed_login(db_session, " Admin.User ")
    assert is_login_rate_limited(db_session, "admin.user") is False
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS - 1):
        record_failed_login(db_session, "ADMIN.USER")
    assert is_login_rate_limited(db_session, "admin.user")


def test_login_rate_limit_separate_identifiers(db_session: Session):
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS - 1):
        record_failed_login(db_session, "192.168.1.1")
    assert not is_login_rate_limited(db_session, "192.168.1.1")

    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS - 1):
        record_failed_login(db_session, "admin")
    assert not is_login_rate_limited(db_session, "admin")

    record_failed_login(db_session, "192.168.1.1")
    assert is_login_rate_limited(db_session, "192.168.1.1")
    assert not is_login_rate_limited(db_session, "admin")

    clear_failed_logins(db_session, "192.168.1.1")
    assert not is_login_rate_limited(db_session, "192.168.1.1")
    assert not is_login_rate_limited(db_session, "admin")


def test_successful_login_clears_failures(db_session: Session):
    identifier = "test_ip"
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS):
        record_failed_login(db_session, identifier)

    assert is_login_rate_limited(db_session, identifier)

    record_successful_login(db_session, identifier)
    db_session.commit()

    clear_failed_logins(db_session, identifier)
    db_session.commit()

    assert not is_login_rate_limited(db_session, identifier)