"""WEB-AUTH-07 verified OWNER email and password-reset contract tests."""

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password, verify_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminAuthToken,
    AdminLoginAttempt,
    AdminPermission,
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
)


OWNER_PASSWORD = "OwnerPass12345!"
NEW_PASSWORD = "NewOwnerPass67890!"
OWNER_EMAIL = "owner@example.test"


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
        AdminAuthToken,
        AuditLog,
    ):
        model.__table__.to_metadata(metadata)
    metadata.create_all(engine)

    db = Session(engine, expire_on_commit=False)
    owner = AdminUser(
        id=1900,
        username="owner-auth07",
        password_hash=hash_password(OWNER_PASSWORD),
        role=AdminRole.OWNER,
        is_active=True,
    )
    db.add(owner)
    db.commit()

    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_admin] = lambda: owner
    client = TestClient(app, raise_server_exceptions=False)

    def cleanup():
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        db.close()
        engine.dispose()

    return client, db, owner, cleanup


@pytest.fixture()
def auth07_env(monkeypatch):
    monkeypatch.setenv("AUTH_EMAIL_DELIVERY_ENABLED", "true")
    monkeypatch.setenv("AUTH_PUBLIC_BASE_URL", "https://auth.example.test")
    monkeypatch.setenv("AUTH_EMAIL_VERIFICATION_TTL_MINUTES", "30")
    monkeypatch.setenv("AUTH_PASSWORD_RESET_TTL_MINUTES", "20")
    env = _create_env()
    yield env
    env[-1]()


def _capture_emails(monkeypatch):
    sent: list[dict[str, str]] = []

    def fake_send_auth_email(*, recipient: str, subject: str, text_body: str):
        sent.append(
            {
                "recipient": recipient,
                "subject": subject,
                "text_body": text_body,
            }
        )

    monkeypatch.setattr(
        "app.services.admin_identity_service.send_auth_email",
        fake_send_auth_email,
    )
    return sent


def _token_from_email(text_body: str) -> str:
    url = text_body.strip().splitlines()[-1]
    values = parse_qs(urlparse(url).query).get("token")
    assert values and values[0]
    return values[0]


def test_owner_email_verification_requires_fresh_password_and_stores_only_hash(
    auth07_env, monkeypatch
):
    client, db, owner, _ = auth07_env
    sent = _capture_emails(monkeypatch)

    denied = client.post(
        "/api/v1/auth/owner-email/request-verification",
        json={"email": OWNER_EMAIL, "owner_password": "wrong-password"},
    )
    assert denied.status_code == 403
    assert sent == []
    assert owner.email is None

    accepted = client.post(
        "/api/v1/auth/owner-email/request-verification",
        json={"email": " OWNER@Example.Test ", "owner_password": OWNER_PASSWORD},
    )
    assert accepted.status_code == 200, accepted.text
    assert owner.email == OWNER_EMAIL
    assert owner.email_verified_at is None
    assert len(sent) == 1
    assert sent[0]["recipient"] == OWNER_EMAIL

    raw_token = _token_from_email(sent[0]["text_body"])
    token_row = db.query(AdminAuthToken).one()
    assert token_row.token_hash != raw_token
    assert raw_token not in token_row.token_hash

    audit_text = " ".join(
        f"{row.action} {row.description or ''} {row.details or ''}"
        for row in db.query(AuditLog).all()
    )
    assert OWNER_PASSWORD not in audit_text
    assert raw_token not in audit_text


def test_owner_email_token_is_single_use_and_marks_verified(auth07_env, monkeypatch):
    client, db, owner, _ = auth07_env
    sent = _capture_emails(monkeypatch)

    requested = client.post(
        "/api/v1/auth/owner-email/request-verification",
        json={"email": OWNER_EMAIL, "owner_password": OWNER_PASSWORD},
    )
    assert requested.status_code == 200
    raw_token = _token_from_email(sent[0]["text_body"])

    verified = client.post(
        "/api/v1/auth/owner-email/verify",
        json={"token": raw_token},
    )
    assert verified.status_code == 200, verified.text
    db.refresh(owner)
    assert owner.email_verified_at is not None

    replay = client.post(
        "/api/v1/auth/owner-email/verify",
        json={"token": raw_token},
    )
    assert replay.status_code == 400

    row = db.query(AdminAuthToken).one()
    assert row.used_at is not None


def test_password_reset_is_non_enumerating_single_use_and_revokes_sessions(
    auth07_env, monkeypatch
):
    client, db, owner, _ = auth07_env
    sent = _capture_emails(monkeypatch)
    owner.email = OWNER_EMAIL
    owner.email_verified_at = datetime.now(timezone.utc)
    db.add(
        AdminSession(
            admin_user_id=owner.id,
            token_hash="a" * 64,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            last_seen_at=datetime.now(timezone.utc),
        )
    )
    db.commit()

    unknown = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "unknown@example.test"},
    )
    known = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": OWNER_EMAIL},
    )
    assert unknown.status_code == known.status_code == 200
    assert unknown.json() == known.json()
    assert len(sent) == 1

    raw_token = _token_from_email(sent[0]["text_body"])
    confirmed = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": NEW_PASSWORD},
    )
    assert confirmed.status_code == 200, confirmed.text
    db.refresh(owner)
    assert verify_password(NEW_PASSWORD, owner.password_hash)
    assert db.query(AdminSession).one().revoked_at is not None

    replay = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": raw_token, "new_password": "AnotherPass12345!"},
    )
    assert replay.status_code == 400


def test_owner_email_login_enforcement_is_fail_closed_after_rollout_flag(
    auth07_env, monkeypatch
):
    client, db, owner, _ = auth07_env
    # Use real session dependency for login response/session creation.
    app.dependency_overrides.pop(get_current_admin, None)
    owner.email = OWNER_EMAIL
    owner.email_verified_at = None
    db.commit()
    monkeypatch.setenv("AUTH_OWNER_EMAIL_LOGIN_ENFORCED", "true")

    username_login = client.post(
        "/api/v1/auth/login",
        json={"username": owner.username, "password": OWNER_PASSWORD},
    )
    unverified_email_login = client.post(
        "/api/v1/auth/login",
        json={"username": OWNER_EMAIL, "password": OWNER_PASSWORD},
    )
    assert username_login.status_code == 401
    assert unverified_email_login.status_code == 401
    assert username_login.json()["detail"] == unverified_email_login.json()["detail"]

    owner.email_verified_at = datetime.now(timezone.utc)
    db.commit()
    verified_email_login = client.post(
        "/api/v1/auth/login",
        json={"username": "OWNER@example.test", "password": OWNER_PASSWORD},
    )
    assert verified_email_login.status_code == 200, verified_email_login.text
    identity = verified_email_login.json()["data"]["user"]
    assert identity["email"] == OWNER_EMAIL
    assert identity["email_verified"] is True


def test_reset_request_when_email_delivery_disabled_keeps_generic_response(
    auth07_env, monkeypatch
):
    client, db, owner, _ = auth07_env
    owner.email = OWNER_EMAIL
    owner.email_verified_at = datetime.now(timezone.utc)
    db.commit()
    monkeypatch.setenv("AUTH_EMAIL_DELIVERY_ENABLED", "false")

    response = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": OWNER_EMAIL},
    )
    assert response.status_code == 200
    assert db.query(AdminAuthToken).count() == 0
