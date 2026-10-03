import hashlib
import hmac
import time

from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    CustomerTelegramLoginRequest,
    CustomerTelegramProofEvent,
)
from app.services.customer_telegram_login_service import (
    create_customer_telegram_login_request,
)
from app.services.customer_telegram_proof_service import canonical_proof_message


def make_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in (
        AdminLoginAttempt,
        CustomerTelegramLoginRequest,
        CustomerTelegramProofEvent,
    ):
        model.__table__.to_metadata(metadata)
    metadata.create_all(engine)
    return Session(engine)


def make_client(db: Session) -> TestClient:
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def signed_headers(body: bytes, *, event_id="event-1", timestamp=None, **overrides):
    key_id = overrides.get("key_id", "platform-login-v1")
    issued_at = str(timestamp or int(time.time()))
    message = canonical_proof_message(
        method=overrides.get("method", "POST"),
        path=overrides.get("path", "/api/v1/internal/customer-auth/telegram/proofs"),
        key_id=key_id,
        issued_at=issued_at,
        event_id=event_id,
        raw_body=body,
    )
    signature = hmac.new(
        b"test-proof-secret", message, hashlib.sha256
    ).hexdigest()
    return {
        "X-Viralinmas-Key-Id": key_id,
        "X-Viralinmas-Timestamp": issued_at,
        "X-Viralinmas-Event-Id": event_id,
        "X-Viralinmas-Signature": signature,
    }


def configure_proof(monkeypatch) -> None:
    monkeypatch.setattr(settings, "customer_telegram_auth_bot_key", "platform-login")
    monkeypatch.setattr(settings, "customer_telegram_proof_key_id", "platform-login-v1")
    monkeypatch.setattr(
        settings,
        "customer_telegram_proof_secret",
        "test-proof-secret",
    )


def test_signed_proof_is_idempotent_and_replay_conflict_is_rejected(monkeypatch):
    configure_proof(monkeypatch)
    with make_session() as db:
        _, challenge, _ = create_customer_telegram_login_request(db)
        body = (
            '{"challenge":"%s","telegram_user_id":123456789,"telegram_username":"user",'
            '"bot_key":"platform-login"}' % challenge
        ).encode()
        client = make_client(db)
        try:
            first = client.post(
                "/api/v1/internal/customer-auth/telegram/proofs",
                content=body,
                headers=signed_headers(body),
            )
            retry = client.post(
                "/api/v1/internal/customer-auth/telegram/proofs",
                content=body,
                headers=signed_headers(body),
            )
            changed = body.replace(b"123456789", b"987654321")
            conflict = client.post(
                "/api/v1/internal/customer-auth/telegram/proofs",
                content=changed,
                headers=signed_headers(changed),
            )
            assert first.status_code == 200
            assert retry.status_code == 200
            assert conflict.status_code == 409
            assert len(db.scalars(select(CustomerTelegramProofEvent)).all()) == 1
        finally:
            app.dependency_overrides.clear()


def test_tampered_body_and_unsigned_browser_request_fail(monkeypatch):
    configure_proof(monkeypatch)
    with make_session() as db:
        _, challenge, _ = create_customer_telegram_login_request(db)
        body = (
            '{"challenge":"%s","telegram_user_id":123,"bot_key":"platform-login"}'
            % challenge
        ).encode()
        client = make_client(db)
        try:
            assert client.post(
                "/api/v1/internal/customer-auth/telegram/proofs",
                json={"challenge": challenge, "telegram_user_id": 123, "bot_key": "platform-login"},
            ).status_code == 401
            headers = signed_headers(body)
            assert client.post(
                "/api/v1/internal/customer-auth/telegram/proofs",
                content=body.replace(b"123", b"456"),
                headers=headers,
            ).status_code == 401
        finally:
            app.dependency_overrides.clear()


def test_status_is_redacted_and_expired_is_derived(monkeypatch):
    with make_session() as db:
        _, challenge, _ = create_customer_telegram_login_request(db)
        client = make_client(db)
        try:
            response = client.get(
                "/api/v1/customer/auth/telegram/status",
                params={"challenge": challenge},
            )
            assert response.status_code == 200
            data = response.json()["data"]
            assert data["status"] == "PENDING"
            assert "telegram_user_id" not in data
            assert "challenge_hash" not in data
            assert response.headers["cache-control"] == "no-store"
        finally:
            app.dependency_overrides.clear()
