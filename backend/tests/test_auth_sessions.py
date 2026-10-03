"""WEB-AUTH-01 session management and ownership boundary tests."""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import COOKIE_NAME, get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminPermission,
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
)


OWNER_ID = 900
ADMIN_A_ID = 901
ADMIN_B_ID = 902


def _create_env():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminUser,
        AdminPermission,
        AdminSession,
        AdminLoginAttempt,
        AuditLog,
    ):
        model.__table__.to_metadata(metadata)
    metadata.create_all(engine)

    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=OWNER_ID,
        username="auth-owner",
        password_hash=hash_password("OwnerPass12345!"),
        role=AdminRole.OWNER,
        is_active=True,
    )
    admin_a = AdminUser(
        id=ADMIN_A_ID,
        username="admin-a",
        password_hash=hash_password("AdminAPass12345!"),
        role=AdminRole.ADMIN,
        is_active=True,
    )
    admin_b = AdminUser(
        id=ADMIN_B_ID,
        username="admin-b",
        password_hash=hash_password("AdminBPass12345!"),
        role=AdminRole.ADMIN,
        is_active=True,
    )
    db.add_all([owner, admin_a, admin_b])
    db.commit()

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app, raise_server_exceptions=False)

    def cleanup():
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        db.close()
        engine.dispose()

    return client, db, owner, admin_a, admin_b, cleanup


@pytest.fixture()
def auth_env():
    env = _create_env()
    yield env
    env[-1]()


def _login(client: TestClient, username: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )


def _login_and_get_session_id(client: TestClient, db: Session, username: str, password: str) -> int:
    resp = _login(client, username, password)
    assert resp.status_code == 200, resp.text
    raw = resp.headers.get("set-cookie", "")
    token = None
    for part in raw.split(";"):
        if part.strip().startswith(f"{COOKIE_NAME}="):
            token = part.strip().split("=", 1)[1]
    assert token, "session cookie missing"
    # Clear TestClient cookie jar so each login acts as a distinct device/session.
    client.cookies.clear()
    client.cookies.set(COOKIE_NAME, token)
    # Hash to find the session row.
    from app.auth.session import hash_session_token
    token_hash = hash_session_token(token)
    row = db.query(AdminSession).filter_by(token_hash=token_hash).one()
    return row.id


def _as_user(user: AdminUser):
    app.dependency_overrides[get_current_admin] = lambda: user


def test_login_sets_httponly_cookie_and_generic_error(auth_env):
    client, _, _, _, _, _ = auth_env
    ok = _login(client, "admin-a", "AdminAPass12345!")
    assert ok.status_code == 200
    cookie = ok.headers.get("set-cookie", "")
    assert f"{COOKIE_NAME}=" in cookie
    assert "HttpOnly" in cookie

    bad_user = _login(client, "no-such-user", "wrong")
    bad_pass = _login(client, "admin-a", "wrong")
    assert bad_user.status_code == 401
    assert bad_pass.status_code == 401
    # Same generic message; no username-valid disclosure.
    assert bad_user.json()["detail"] == bad_pass.json()["detail"]
    assert "admin-a" not in bad_user.json()["detail"].lower()


def test_rate_limit_blocks_repeated_failures(auth_env):
    client, db, _, _, _, _ = auth_env
    for _ in range(5):
        r = _login(client, "admin-a", "wrong-password")
        assert r.status_code == 401
    # 6th bad attempt blocked by throttle but with same generic error.
    blocked = _login(client, "admin-a", "wrong-password")
    assert blocked.status_code == 401
    assert blocked.json()["detail"] == "Username atau password salah."


def test_successful_login_resets_throttle(auth_env):
    client, db, _, _, _, _ = auth_env
    for _ in range(4):
        _login(client, "admin-a", "wrong")
    good = _login(client, "admin-a", "AdminAPass12345!")
    assert good.status_code == 200
    # After success, 4 more bad attempts should still be allowed (not blocked).
    client.cookies.clear()
    for _ in range(4):
        r = _login(client, "admin-a", "wrong")
        assert r.status_code == 401


def test_rate_limit_window_expires(auth_env):
    client, _, _, _, _, _ = auth_env
    now = datetime.now(timezone.utc)
    with patch("app.services.auth_service._utcnow", return_value=now):
        for _ in range(5):
            assert _login(client, "admin-a", "wrong").status_code == 401
        assert _login(client, "admin-a", "wrong").status_code == 401

    with patch(
        "app.services.auth_service._utcnow",
        return_value=now + timedelta(minutes=6),
    ):
        # Expired attempts no longer block a good login.
        assert _login(client, "admin-a", "AdminAPass12345!").status_code == 200


def test_list_revoke_and_revoke_others(auth_env):
    client, db, _, admin_a, _, _ = auth_env
    _as_user(admin_a)

    sid1 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    token1 = client.cookies.get(COOKIE_NAME)
    sid2 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    token2 = client.cookies.get(COOKIE_NAME)
    sid3 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    token3 = client.cookies.get(COOKIE_NAME)

    # Current token points at third session.
    assert sid3 != sid1 != sid2
    listed = client.get("/api/v1/auth/sessions")
    assert listed.status_code == 200
    body = listed.json()["data"]
    assert len(body["sessions"]) == 3
    assert body["current_session_id"] == sid3
    assert sum(1 for s in body["sessions"] if s["is_current"]) == 1
    # Secret token/hash must never be present in serialized response.
    dumped = listed.text.lower()
    assert "token_hash" not in dumped
    assert token1 not in listed.text
    assert token2 not in listed.text
    assert token3 not in listed.text

    # Revoke one owned non-current session.
    revoked = client.post(
        "/api/v1/auth/sessions/revoke",
        json={"session_id": sid1},
    )
    assert revoked.status_code == 200
    db.expire_all()
    assert db.get(AdminSession, sid1).revoked_at is not None

    # Revoke every other active session, preserving current sid3.
    others = client.post("/api/v1/auth/sessions/revoke-all-others")
    assert others.status_code == 200
    assert others.json()["data"]["revoked_count"] == 1
    db.expire_all()
    assert db.get(AdminSession, sid2).revoked_at is not None
    assert db.get(AdminSession, sid3).revoked_at is None

    listed_after = client.get("/api/v1/auth/sessions")
    assert listed_after.status_code == 200
    sessions_after = listed_after.json()["data"]["sessions"]
    assert [s["id"] for s in sessions_after] == [sid3]
    assert sessions_after[0]["is_current"] is True


def test_cannot_revoke_missing_or_already_revoked_session(auth_env):
    client, db, _, admin_a, _, _ = auth_env
    _as_user(admin_a)
    sid = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")

    first = client.post("/api/v1/auth/sessions/revoke", json={"session_id": sid})
    assert first.status_code == 200
    second = client.post("/api/v1/auth/sessions/revoke", json={"session_id": sid})
    assert second.status_code == 404
    missing = client.post("/api/v1/auth/sessions/revoke", json={"session_id": 999999})
    assert missing.status_code == 404


def test_session_ownership_enforced_across_admins(auth_env):
    client, db, _, admin_a, admin_b, _ = auth_env
    _as_user(admin_a)
    victim_id = _login_and_get_session_id(client, db, "admin-b", "AdminBPass12345!")

    # Acting as admin-a cannot revoke admin-b's session.
    response = client.post(
        "/api/v1/auth/sessions/revoke",
        json={"session_id": victim_id},
    )
    assert response.status_code == 404
    db.expire_all()
    assert db.get(AdminSession, victim_id).revoked_at is None

    # Switching identity to admin-b permits revoking its own session.
    _as_user(admin_b)
    response2 = client.post(
        "/api/v1/auth/sessions/revoke",
        json={"session_id": victim_id},
    )
    assert response2.status_code == 200


def test_sessions_sanitize_user_agent_and_only_active_returned(auth_env):
    client, db, _, admin_a, _, _ = auth_env
    _as_user(admin_a)
    now = datetime.now(timezone.utc)
    active = AdminSession(
        admin_user_id=admin_a.id,
        token_hash="a" * 64,
        expires_at=now + timedelta(hours=1),
        user_agent="line1\nline2\x00" + "x" * 500,
    )
    expired = AdminSession(
        admin_user_id=admin_a.id,
        token_hash="b" * 64,
        expires_at=now - timedelta(seconds=1),
    )
    revoked = AdminSession(
        admin_user_id=admin_a.id,
        token_hash="c" * 64,
        expires_at=now + timedelta(hours=1),
        revoked_at=now,
    )
    db.add_all([active, expired, revoked])
    db.commit()

    response = client.get("/api/v1/auth/sessions")
    assert response.status_code == 200
    sessions = response.json()["data"]["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["id"] == active.id
    ua = sessions[0]["user_agent"]
    assert len(ua) <= 256
    assert "\n" not in ua
    assert "\x00" not in ua


def test_audit_events_for_revoke_and_logout_others(auth_env):
    client, db, _, admin_a, _, _ = auth_env
    _as_user(admin_a)
    sid1 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    sid2 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")

    client.post("/api/v1/auth/sessions/revoke", json={"session_id": sid1})
    client.post("/api/v1/auth/sessions/revoke-all-others")

    events = db.query(AuditLog).filter(
        AuditLog.action.in_(["auth.session_revoke", "auth.logout_all_others"])
    ).all()
    assert {e.action for e in events} == {
        "auth.session_revoke",
        "auth.logout_all_others",
    }
    for event in events:
        text = f"{event.description} {event.details}".lower()
        assert "password" not in text
        assert "cookie" not in text
        assert "token" not in text
