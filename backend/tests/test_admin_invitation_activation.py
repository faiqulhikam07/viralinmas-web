"""WEB-AUTH-08 ADMIN PENDING -> approval -> invitation -> activation tests."""

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password, verify_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    ACTIVE_ADMIN_STATUS,
    ADMIN_APPROVAL_PURPOSE,
    ADMIN_INVITATION_PURPOSE,
    PASSWORD_RESET_PURPOSE,
    AdminAuthToken,
    AdminLoginAttempt,
    AdminPermission,
    AdminRole,
    AdminSession,
    AdminUser,
    AuditLog,
)


OWNER_PASSWORD = "OwnerPass12345!"
OWNER_EMAIL = "owner@example.test"
ADMIN_EMAIL = "admin-invite@example.test"
ADMIN_PASSWORD = "InvitedAdminPass12345!"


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
        id=1950,
        username="owner-auth08",
        password_hash=hash_password(OWNER_PASSWORD),
        role=AdminRole.OWNER,
        is_active=True,
        admin_status=ACTIVE_ADMIN_STATUS,
        email=OWNER_EMAIL,
        email_verified_at=datetime.now(timezone.utc),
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
def auth08_env(monkeypatch):
    monkeypatch.setenv("AUTH_EMAIL_DELIVERY_ENABLED", "true")
    monkeypatch.setenv("AUTH_PUBLIC_BASE_URL", "https://auth.example.test")
    monkeypatch.setenv("AUTH_ADMIN_APPROVAL_TTL_MINUTES", "1440")
    monkeypatch.setenv("AUTH_ADMIN_INVITATION_TTL_MINUTES", "1440")
    env = _create_env()
    yield env
    env[-1]()


def _capture_emails(monkeypatch):
    sent = []

    def fake_send_auth_email(*, recipient, subject, text_body):
        sent.append(
            {"recipient": recipient, "subject": subject, "text_body": text_body}
        )

    monkeypatch.setattr(
        "app.services.admin_identity_service.send_auth_email",
        fake_send_auth_email,
    )
    return sent


def _token_from_email(text_body):
    url = text_body.strip().splitlines()[-1]
    values = parse_qs(urlparse(url).query).get("token")
    assert values and values[0]
    return values[0]


def _invite(client, username="invited-admin", email=ADMIN_EMAIL):
    response = client.post(
        "/api/v1/admins/invites",
        json={
            "username": username,
            "email": email,
            "owner_password": OWNER_PASSWORD,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_invited_admin_has_no_privilege_before_activation(auth08_env, monkeypatch):
    client, db, _, _ = auth08_env
    sent = _capture_emails(monkeypatch)

    created = _invite(client)
    admin = db.get(AdminUser, created["id"])
    assert admin.is_active is False
    assert created["admin_status"] == "PENDING"
    assert created["permissions"] == []
    assert len(sent) == 1
    assert sent[0]["recipient"] == OWNER_EMAIL

    app.dependency_overrides.pop(get_current_admin, None)
    try:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "invited-admin", "password": "whatever-password-123"},
        )
        assert login.status_code == 401
    finally:
        owner = db.scalar(select(AdminUser).where(AdminUser.id == 1950))
        app.dependency_overrides[get_current_admin] = lambda: owner


def test_approval_requires_valid_token_and_is_single_use(auth08_env, monkeypatch):
    client, db, _, _ = auth08_env
    _capture_emails(monkeypatch)

    created = _invite(client)
    approval_row = db.scalar(
        select(AdminAuthToken).where(
            AdminAuthToken.admin_user_id == created["id"],
            AdminAuthToken.purpose == ADMIN_APPROVAL_PURPOSE,
        )
    )
    assert approval_row is not None

    invalid = client.post(
        "/api/v1/admins/invites/approve",
        json={"token": "invalid-token"},
    )
    assert invalid.status_code == 400
    assert db.get(AdminUser, created["id"]).admin_status == "PENDING"


def test_full_invitation_activation_happy_path(auth08_env, monkeypatch):
    client, db, _, _ = auth08_env
    sent = _capture_emails(monkeypatch)

    created = _invite(client)
    approval_token = _token_from_email(sent[0]["text_body"])
    approved = client.post(
        "/api/v1/admins/invites/approve",
        json={"token": approval_token},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["data"]["admin_status"] == "INVITED"
    assert len(sent) == 2
    assert sent[1]["recipient"] == ADMIN_EMAIL

    replay_approval = client.post(
        "/api/v1/admins/invites/approve",
        json={"token": approval_token},
    )
    assert replay_approval.status_code == 400

    invitation_token = _token_from_email(sent[1]["text_body"])
    activated = client.post(
        "/api/v1/admins/invites/activate",
        json={"token": invitation_token, "new_password": ADMIN_PASSWORD},
    )
    assert activated.status_code == 200, activated.text
    payload = activated.json()["data"]
    assert payload["admin_status"] == "ACTIVE"
    assert payload["is_active"] is True
    assert payload["email_verified"] is True
    assert payload["permissions"]

    admin = db.get(AdminUser, created["id"])
    assert admin.is_active is True
    assert verify_password(ADMIN_PASSWORD, admin.password_hash)
    assert admin.email_verified_at is not None

    replay_activation = client.post(
        "/api/v1/admins/invites/activate",
        json={"token": invitation_token, "new_password": "AnotherPass12345!"},
    )
    assert replay_activation.status_code == 400

    tokens = db.scalars(
        select(AdminAuthToken).where(AdminAuthToken.admin_user_id == created["id"])
    ).all()
    assert tokens
    assert all(row.used_at is not None for row in tokens)

    token_text = " ".join(
        f"{row.token_hash}" for row in db.scalars(select(AdminAuthToken)).all()
    )
    assert approval_token not in token_text
    assert invitation_token not in token_text

    audit_text = " ".join(
        f"{row.action} {row.description or ''}"
        for row in db.scalars(select(AuditLog)).all()
    )
    assert approval_token not in audit_text
    assert invitation_token not in audit_text
    assert ADMIN_PASSWORD not in audit_text


def test_activation_login_session_matches_architecture(auth08_env, monkeypatch):
    client, db, _, _ = auth08_env
    sent = _capture_emails(monkeypatch)

    created = _invite(client)
    client.post(
        "/api/v1/admins/invites/approve",
        json={"token": _token_from_email(sent[0]["text_body"])},
    )
    activated = client.post(
        "/api/v1/admins/invites/activate",
        json={
            "token": _token_from_email(sent[1]["text_body"]),
            "new_password": ADMIN_PASSWORD,
        },
    )
    assert activated.status_code == 200

    app.dependency_overrides.pop(get_current_admin, None)
    try:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "invited-admin", "password": ADMIN_PASSWORD},
        )
        assert login.status_code == 200, login.text
        assert login.json()["data"]["user"]["permissions"]
    finally:
        owner = db.scalar(select(AdminUser).where(AdminUser.id == 1950))
        app.dependency_overrides[get_current_admin] = lambda: owner


def test_expired_and_wrong_purpose_tokens_fail_closed(auth08_env, monkeypatch):
    client, db, _, _ = auth08_env
    sent = _capture_emails(monkeypatch)

    created = _invite(client, username="expiry-admin", email="expiry@example.test")
    approval_token = _token_from_email(sent[0]["text_body"])
    row = db.scalar(
        select(AdminAuthToken).where(
            AdminAuthToken.admin_user_id == created["id"],
            AdminAuthToken.purpose == ADMIN_APPROVAL_PURPOSE,
        )
    )
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    expired = client.post(
        "/api/v1/admins/invites/approve",
        json={"token": approval_token},
    )
    assert expired.status_code == 400

    reset_row = AdminAuthToken(
        admin_user_id=created["id"],
        purpose=PASSWORD_RESET_PURPOSE,
        token_hash="f" * 64,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db.add(reset_row)
    db.commit()
    assert (
        client.post(
            "/api/v1/admins/invites/approve",
            json={"token": "f" * 64},
        ).status_code
        == 400
    )


def test_invite_requires_fresh_owner_password_and_admin_cannot_invite(
    auth08_env, monkeypatch
):
    client, db, _, _ = auth08_env
    _capture_emails(monkeypatch)

    denied = client.post(
        "/api/v1/admins/invites",
        json={
            "username": "nope-admin",
            "email": "nope@example.test",
            "owner_password": "wrong-password",
        },
    )
    assert denied.status_code == 403
    assert (
        db.scalar(select(AdminUser).where(AdminUser.username == "nope-admin")) is None
    )

    active_admin = AdminUser(
        username="active-admin-08",
        password_hash=hash_password("ActiveAdminPass12345!"),
        role=AdminRole.ADMIN,
        is_active=True,
        admin_status=ACTIVE_ADMIN_STATUS,
    )
    db.add(active_admin)
    db.commit()
    app.dependency_overrides[get_current_admin] = lambda: active_admin
    forbidden = client.post(
        "/api/v1/admins/invites",
        json={
            "username": "nope-admin",
            "email": "nope@example.test",
            "owner_password": OWNER_PASSWORD,
        },
    )
    assert forbidden.status_code == 403


def test_invitation_token_does_not_grant_password_reset(auth08_env, monkeypatch):
    client, db, _, _ = auth08_env
    sent = _capture_emails(monkeypatch)

    created = _invite(
        client, username="purpose-admin", email="purpose@example.test"
    )
    approval_token = _token_from_email(sent[0]["text_body"])
    wrong_purpose = client.post(
        "/api/v1/admins/invites/activate",
        json={"token": approval_token, "new_password": ADMIN_PASSWORD},
    )
    assert wrong_purpose.status_code == 400
    assert db.get(AdminUser, created["id"]).is_active is False

    invitation_row = db.scalar(
        select(AdminAuthToken).where(
            AdminAuthToken.admin_user_id == created["id"],
            AdminAuthToken.purpose == ADMIN_INVITATION_PURPOSE,
        )
    )
    assert invitation_row is None
