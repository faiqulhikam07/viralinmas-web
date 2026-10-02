"""WEB-AUTH-02 sensitive-action re-auth baseline tests.

The slice under test starts after authentication. WEB-AUTH-01 already covers
cookie/session authentication separately, so these tests override
``get_current_admin`` directly. This also avoids SQLite's loss of timezone
metadata on DateTime columns from turning the unrelated session-expiry check
into a naive-vs-aware datetime failure.
"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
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


OWNER_PASSWORD = "OwnerPass12345!"
NEW_ADMIN_PASSWORD = "NewAdminPass12345!"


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
        id=950,
        username="reauth-owner",
        password_hash=hash_password(OWNER_PASSWORD),
        role=AdminRole.OWNER,
        is_active=True,
    )
    target = AdminUser(
        id=951,
        username="reauth-admin",
        password_hash=hash_password("TargetAdminPass12345!"),
        role=AdminRole.ADMIN,
        is_active=True,
    )
    db.add_all([owner, target])
    db.commit()

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app, raise_server_exceptions=True)

    def cleanup():
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        db.close()
        engine.dispose()

    return client, db, owner, target, cleanup


@pytest.fixture()
def reauth_env():
    env = _create_env()
    yield env
    env[-1]()


def test_create_admin_requires_fresh_owner_password(reauth_env):
    client, db, _, _, _ = reauth_env
    payload = {
        "username": "created-admin",
        "password": NEW_ADMIN_PASSWORD,
    }

    missing = client.post("/api/v1/admins", json=payload)
    assert missing.status_code == 422

    wrong = client.post(
        "/api/v1/admins",
        json={**payload, "owner_password": "definitely-wrong"},
    )
    assert wrong.status_code == 403
    assert db.scalar(select(AdminUser).where(AdminUser.username == "created-admin")) is None

    ok = client.post(
        "/api/v1/admins",
        json={**payload, "owner_password": OWNER_PASSWORD},
    )
    assert ok.status_code == 201, ok.text
    created = db.scalar(select(AdminUser).where(AdminUser.username == "created-admin"))
    assert created is not None
    assert created.role == AdminRole.ADMIN


def test_status_change_reauths_before_target_lookup_and_revokes_sessions(reauth_env):
    client, db, _, target, _ = reauth_env
    target_session = AdminSession(
        admin_user_id=target.id,
        token_hash="a" * 64,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db.add(target_session)
    db.commit()

    wrong = client.patch(
        f"/api/v1/admins/{target.id}",
        json={"is_active": False, "owner_password": "wrong"},
    )
    assert wrong.status_code == 403
    assert db.get(AdminUser, target.id).is_active is True
    assert db.get(AdminSession, target_session.id).revoked_at is None

    hidden_probe = client.patch(
        "/api/v1/admins/999999",
        json={"is_active": False, "owner_password": "wrong"},
    )
    assert hidden_probe.status_code == 403

    ok = client.patch(
        f"/api/v1/admins/{target.id}",
        json={"is_active": False, "owner_password": OWNER_PASSWORD},
    )
    assert ok.status_code == 200, ok.text
    assert db.get(AdminUser, target.id).is_active is False
    assert db.get(AdminSession, target_session.id).revoked_at is not None


def test_reauth_failures_are_throttled_and_expire(reauth_env):
    client, db, _, _, _ = reauth_env
    payload = {
        "username": "throttle-admin",
        "password": NEW_ADMIN_PASSWORD,
    }

    for _ in range(5):
        failed = client.post(
            "/api/v1/admins",
            json={**payload, "owner_password": "wrong"},
        )
        assert failed.status_code == 403

    blocked_correct_password = client.post(
        "/api/v1/admins",
        json={**payload, "owner_password": OWNER_PASSWORD},
    )
    assert blocked_correct_password.status_code == 403

    old = datetime.now(timezone.utc) - timedelta(minutes=10)
    attempts = db.scalars(
        select(AdminLoginAttempt).where(AdminLoginAttempt.identifier.like("reauth:%"))
    ).all()
    assert attempts
    for attempt in attempts:
        attempt.attempt_at = old
    db.commit()

    allowed = client.post(
        "/api/v1/admins",
        json={**payload, "owner_password": OWNER_PASSWORD},
    )
    assert allowed.status_code == 201, allowed.text


def test_reauth_secrets_are_not_persisted_in_attempts_or_audit(reauth_env):
    client, db, _, _, _ = reauth_env
    client.post(
        "/api/v1/admins",
        json={
            "username": "secret-check-admin",
            "password": NEW_ADMIN_PASSWORD,
            "owner_password": "wrong-secret-value",
        },
    )
    created = client.post(
        "/api/v1/admins",
        json={
            "username": "secret-check-admin",
            "password": NEW_ADMIN_PASSWORD,
            "owner_password": OWNER_PASSWORD,
        },
    )
    assert created.status_code == 201, created.text

    identifiers = " ".join(
        row.identifier for row in db.scalars(select(AdminLoginAttempt)).all()
    )
    descriptions = " ".join(
        row.description or "" for row in db.scalars(select(AuditLog)).all()
    )
    combined = identifiers + " " + descriptions
    assert OWNER_PASSWORD not in combined
    assert NEW_ADMIN_PASSWORD not in combined
    assert "wrong-secret-value" not in combined


def test_admin_role_cannot_use_owner_sensitive_mutations(reauth_env):
    client, db, _, target, _ = reauth_env
    app.dependency_overrides[get_current_admin] = lambda: target

    denied = client.post(
        "/api/v1/admins",
        json={
            "username": "forbidden-admin",
            "password": NEW_ADMIN_PASSWORD,
            "owner_password": "TargetAdminPass12345!",
        },
    )
    assert denied.status_code == 403
    assert db.scalar(select(AdminUser).where(AdminUser.username == "forbidden-admin")) is None
