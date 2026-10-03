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


def test_list_revoke_and_revoke_others(auth_env):
    client, db, _, admin_a, _, _ = auth_env
    _as_user(admin_a)

    sid1 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    sid2 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    sid3 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")

    # Stored metadata may contain unexpected control chars, but the API only
    # returns bounded display-safe user-agent text.
    db.get(AdminSession, sid1).user_agent = "Browser\x00\nAgent\x7f"
    db.commit()

    # Current session is sid3 (last login cookie retained).
    listed = client.get("/api/v1/auth/sessions")
    assert listed.status_code == 200
    data = listed.json()["data"]
    assert data["current_session_id"] == sid3
    ids = {s["id"] for s in data["sessions"]}
    assert {sid1, sid2, sid3} <= ids
    # No token or hash exposure.
    body = listed.text
    assert "token_hash" not in body
    assert "session_token" not in body

    sanitized = [s for s in data["sessions"] if s["id"] == sid1][0]["user_agent"]
    assert sanitized == "BrowserAgent"

    # Current session flagged.
    current = [s for s in data["sessions"] if s["id"] == sid3][0]
    assert current["is_current"] is True
    others = [s for s in data["sessions"] if s["id"] in (sid1, sid2)]
    assert all(s["is_current"] is False for s in others)

    # Revoke one owned session.
    revoked = client.post("/api/v1/auth/sessions/revoke", json={"session_id": sid1})
    assert revoked.status_code == 200
    assert db.get(AdminSession, sid1).revoked_at is not None

    # Revoked sessions disappear from the active-session list.
    active_ids = {
        s["id"] for s in client.get("/api/v1/auth/sessions").json()["data"]["sessions"]
    }
    assert sid1 not in active_ids

    # Revoke a non-existent session -> 404.
    missing = client.post("/api/v1/auth/sessions/revoke", json={"session_id": 999999})
    assert missing.status_code == 404

    # Revoke all other sessions; current must survive.
    result = client.post("/api/v1/auth/sessions/revoke-all-others")
    assert result.status_code == 200
    assert result.json()["data"]["revoked_count"] == 1
    assert db.get(AdminSession, sid2).revoked_at is not None
    assert db.get(AdminSession, sid3).revoked_at is None

    final_ids = {
        s["id"] for s in client.get("/api/v1/auth/sessions").json()["data"]["sessions"]
    }
    assert final_ids == {sid3}

    # Still authenticated on the surviving session.
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200


def test_session_ownership_enforced_across_admins(auth_env):
    client, db, _, admin_a, admin_b, _ = auth_env
    _as_user(admin_a)
    victim_id = _login_and_get_session_id(client, db, "admin-b", "AdminBPass12345!")

    # admin-a must not be able to revoke admin-b's session.
    attempt = client.post("/api/v1/auth/sessions/revoke", json={"session_id": victim_id})
    assert attempt.status_code == 404
    assert db.get(AdminSession, victim_id).revoked_at is None

    # admin-a's own list never includes admin-b's sessions.
    listed = client.get("/api/v1/auth/sessions").json()["data"]
    assert victim_id not in {s["id"] for s in listed["sessions"]}


def test_unauthorized_denied_and_owner_cannot_read_other_tokens(auth_env):
    client, _, owner, admin_a, _, _ = auth_env
    app.dependency_overrides.pop(get_current_admin, None)
    client.cookies.clear()

    for method, path in [
        ("get", "/api/v1/auth/sessions"),
        ("post", "/api/v1/auth/sessions/revoke"),
        ("post", "/api/v1/auth/sessions/revoke-all-others"),
    ]:
        if method == "get":
            r = client.get(path)
        else:
            r = client.post(path, json={"session_id": 1} if "revoke" == path.split("/")[-1] else {})
        assert r.status_code == 401

    # OWNER has no endpoint that returns other admins' raw session tokens.
    _as_user(owner)
    listed = client.get("/api/v1/auth/sessions").json()["data"]
    assert all(s.get("token_hash") is None for s in listed["sessions"])


def test_audit_events_for_revoke_and_logout_others(auth_env):
    client, db, _, admin_a, _, _ = auth_env
    _as_user(admin_a)
    sid1 = _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")
    _login_and_get_session_id(client, db, "admin-a", "AdminAPass12345!")

    client.post("/api/v1/auth/sessions/revoke", json={"session_id": sid1})
    client.post("/api/v1/auth/sessions/revoke-all-others")

    actions = {row.action for row in db.query(AuditLog).filter_by(admin_user_id=ADMIN_A_ID).all()}
    assert "auth.session_revoke" in actions
    assert "auth.logout_all_others" in actions

    # No secret material inside audit rows.
    for row in db.query(AuditLog).all():
        blob = f"{row.description or ''} {row.details or ''}".lower()
        assert "token" not in blob
        assert "cookie" not in blob
        assert "password" not in blob
