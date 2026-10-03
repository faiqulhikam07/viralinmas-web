import hashlib
import hmac
import time
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine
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
from app.services.customer_telegram_login_bot_service import (
    CustomerLoginBotError,
    parse_login_update,
    send_proof_to_web,
    validate_login_bot_config,
)
from app.services.customer_telegram_login_service import (
    create_customer_telegram_login_request,
)
from app.services.customer_telegram_proof_service import (
    canonical_proof_message,
    expected_signature,
)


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


def configure_proof(monkeypatch) -> None:
    monkeypatch.setattr(settings, "customer_telegram_auth_bot_key", "platform-login")
    monkeypatch.setattr(settings, "customer_telegram_proof_key_id", "platform-login-v1")
    monkeypatch.setattr(
        settings,
        "customer_telegram_proof_secret",
        "test-proof-secret",
    )
    monkeypatch.setattr(settings, "customer_telegram_login_bot_token", "123456:ABC-DEF")


def test_missing_config_fails_closed():
    cfg = MagicMock()
    cfg.customer_telegram_login_bot_token = ""
    cfg.customer_telegram_auth_bot_key = ""
    cfg.customer_telegram_proof_key_id = ""
    cfg.customer_telegram_proof_secret = None

    with pytest.raises(CustomerLoginBotError, match="not configured"):
        validate_login_bot_config(cfg)


def test_parse_login_update_valid():
    update = {
        "update_id": 999111,
        "message": {
            "chat": {"id": 123, "type": "private"},
            "from": {"id": 456789, "username": "testuser"},
            "text": "/start abcdefghijklmnopqrstuvwxyz0123456789",
        },
    }
    parsed = parse_login_update(update)
    assert parsed is not None
    assert parsed["update_id"] == 999111
    assert parsed["telegram_user_id"] == 456789
    assert parsed["telegram_username"] == "testuser"
    assert parsed["challenge"] == "abcdefghijklmnopqrstuvwxyz0123456789"


def test_parse_login_update_invalid_ignored():
    # Non-private chat
    assert parse_login_update({
        "update_id": 1,
        "message": {
            "chat": {"id": 123, "type": "group"},
            "from": {"id": 456},
            "text": "/start abcdefghijklmnopqrstuvwxyz0123456789",
        },
    }) is None

    # No challenge / short challenge
    assert parse_login_update({
        "update_id": 2,
        "message": {
            "chat": {"id": 123, "type": "private"},
            "from": {"id": 456},
            "text": "/start short",
        },
    }) is None

    # Missing start prefix
    assert parse_login_update({
        "update_id": 3,
        "message": {
            "chat": {"id": 123, "type": "private"},
            "from": {"id": 456},
            "text": "hello",
        },
    }) is None

    # Invalid user id
    assert parse_login_update({
        "update_id": 4,
        "message": {
            "chat": {"id": 123, "type": "private"},
            "from": {"id": 0},
            "text": "/start abcdefghijklmnopqrstuvwxyz0123456789",
        },
    }) is None


def test_send_proof_to_web_parity_and_success(monkeypatch):
    configure_proof(monkeypatch)
    with make_session() as db:
        _, challenge, _ = create_customer_telegram_login_request(db)
        client = make_client(db)
        try:
            original_post = httpx.Client.post

            def mock_post(self_client, url, content=None, headers=None, **kwargs):
                if "testserver" in url:
                    res = client.post(
                        "/api/v1/internal/customer-auth/telegram/proofs",
                        content=content,
                        headers=headers,
                    )
                    return httpx.Response(res.status_code, content=res.content, headers=res.headers)
                return original_post(self_client, url, content=content, headers=headers, **kwargs)

            monkeypatch.setattr(httpx.Client, "post", mock_post)

            res = send_proof_to_web(
                web_url="http://testserver",
                key_id="platform-login-v1",
                secret="test-proof-secret",
                bot_key="platform-login",
                challenge=challenge,
                telegram_user_id=123456789,
                telegram_username="testuser",
                event_id="update-999",
            )
            assert res.get("data", {}).get("status") == "VERIFIED"

            # Test duplicate update / idempotency (same event_id)
            res_idempotent = send_proof_to_web(
                web_url="http://testserver",
                key_id="platform-login-v1",
                secret="test-proof-secret",
                bot_key="platform-login",
                challenge=challenge,
                telegram_user_id=123456789,
                telegram_username="testuser",
                event_id="update-999",
            )
            assert res_idempotent.get("data", {}).get("status") == "VERIFIED"
        finally:
            app.dependency_overrides.clear()


def test_send_proof_retry_behavior(monkeypatch):
    configure_proof(monkeypatch)
    calls = {"count": 0}

    def mock_post_failing(self_client, url, content=None, headers=None, **kwargs):
        calls["count"] += 1
        if calls["count"] < 3:
            return httpx.Response(502, content=b"Bad Gateway")
        return httpx.Response(200, json={"status": "success", "data": {"status": "VERIFIED"}})

    monkeypatch.setattr(httpx.Client, "post", mock_post_failing)

    res = send_proof_to_web(
        web_url="http://testserver",
        key_id="platform-login-v1",
        secret="test-proof-secret",
        bot_key="platform-login",
        challenge="abcdefghijklmnopqrstuvwxyz0123456789",
        telegram_user_id=123,
        telegram_username=None,
        event_id="event-retry",
        max_attempts=3,
    )
    assert calls["count"] == 3
    assert res.get("data", {}).get("status") == "VERIFIED"
