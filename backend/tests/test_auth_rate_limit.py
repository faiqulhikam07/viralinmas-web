import pytest
from datetime import datetime, timedelta, timezone
from app.services.auth_service import (
    is_login_rate_limited,
    record_failed_login,
    clear_failed_logins,
    LOGIN_MAX_FAILED_ATTEMPTS,
    LOGIN_LOCKOUT_WINDOW,
    _failed_login_attempts
)

@pytest.fixture(autouse=True)
def reset_rate_limiter():
    _failed_login_attempts.clear()
    yield
    _failed_login_attempts.clear()

def test_login_rate_limit_allows_under_threshold():
    identifier = "test_ip"
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS - 1):
        record_failed_login(identifier)

    assert not is_login_rate_limited(identifier)

def test_login_rate_limit_blocks_at_threshold():
    identifier = "test_ip"
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS):
        record_failed_login(identifier)

    assert is_login_rate_limited(identifier)

def test_login_rate_limit_expires():
    identifier = "test_ip"
    # Backdate failures to just outside the window
    now = datetime.now(timezone.utc)
    old_time = now - LOGIN_LOCKOUT_WINDOW - timedelta(seconds=1)

    _failed_login_attempts[identifier] = [old_time] * LOGIN_MAX_FAILED_ATTEMPTS

    assert not is_login_rate_limited(identifier)
    assert identifier not in _failed_login_attempts

def test_clear_failed_logins():
    identifier = "test_ip"
    record_failed_login(identifier)
    clear_failed_logins(identifier)

    assert not is_login_rate_limited(identifier)
    assert identifier not in _failed_login_attempts


def test_login_rate_limit_normalizes_username():
    record_failed_login(" Admin.User ")
    assert is_login_rate_limited("admin.user") is False
    for _ in range(LOGIN_MAX_FAILED_ATTEMPTS - 1):
        record_failed_login("ADMIN.USER")
    assert is_login_rate_limited("admin.user")


def test_login_rate_limit_bounds_identifiers():
    from app.services.auth_service import _MAX_RATE_LIMIT_IDENTIFIERS

    for index in range(_MAX_RATE_LIMIT_IDENTIFIERS + 100):
        record_failed_login(f"invalid-{index}")
    assert len(_failed_login_attempts) <= _MAX_RATE_LIMIT_IDENTIFIERS
