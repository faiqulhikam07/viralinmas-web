"""B06 support action API, outbox, lifecycle, and delivery safety tests."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.v1.payment_support import router
from app.auth.password import hash_password
from app.auth.rbac import require_owner
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    AdminLoginAttempt,
    PaymentSupportTicket,
    TelegramAction,
)
from app.services.payment_support_worker_service import (
    PaymentSupportDeliveryAmbiguousError,
    execute_support_action,
    recover_stale_support_actions,
)
from app.services.telegram_api_client import TelegramApiClient
from app.services.telegram_worker_service import (
    InvalidTelegramActionTransitionError,
    ensure_failed_action_retry_is_safe,
)


MODELS = (AdminUser, AdminLoginAttempt, PaymentSupportTicket, TelegramAction, AuditLog)

OWNER_PASSWORD = "SyntheticSupportOwner12345!"


def action_body(request_id="b06-action-0001"):
    return {"request_id": request_id, "owner_password": OWNER_PASSWORD}


def reply_body(request_id="b06-reply-0001", message="Kami sedang membantu."):
    return {
        "request_id": request_id,
        "message": message,
        "owner_password": OWNER_PASSWORD,
    }


@pytest.fixture
def support_api(monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    metadata = MetaData()
    for model in MODELS:
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
            if column.primary_key and isinstance(column.type, BigInteger):
                column.type = Integer()
        if model is TelegramAction:
            table.c.payload.server_default = None
        if model is PaymentSupportTicket:
            table.c.legacy_owner_message_refs.server_default = None
    metadata.create_all(engine)

    telegram_request = Mock(
        side_effect=AssertionError("Telegram calls forbidden in B06 API tests")
    )
    network_request = Mock(side_effect=AssertionError("HTTP network forbidden"))
    monkeypatch.setattr(TelegramApiClient, "_request", telegram_request)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", network_request)

    previous_overrides = app.dependency_overrides.copy()
    with Session(engine, expire_on_commit=False) as db:
        owner = AdminUser(
            id=7,
            username="b06-owner",
            password_hash=hash_password(OWNER_PASSWORD),
            role=AdminRole.OWNER,
            is_active=True,
        )
        admin = AdminUser(
            id=8,
            username="b06-admin",
            password_hash="fake",
            role=AdminRole.ADMIN,
            is_active=True,
        )
        db.add_all(
            [
                owner,
                admin,
                PaymentSupportTicket(
                    id=41,
                    user_id=1001,
                    first_name="B06 User",
                    username="b06_user",
                    topic="Pembayaran",
                    message="Mohon bantuan.",
                    status="open",
                    created_at=__import__("datetime").datetime.now(
                        __import__("datetime").timezone.utc
                    ),
                    legacy_owner_message_refs=[],
                ),
                PaymentSupportTicket(
                    id=42,
                    user_id=1002,
                    first_name="Other User",
                    username=None,
                    topic="Akses",
                    message="Ticket lain.",
                    status="open",
                    created_at=__import__("datetime").datetime.now(
                        __import__("datetime").timezone.utc
                    ),
                    legacy_owner_message_refs=[],
                ),
            ]
        )
        db.commit()
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[get_current_admin] = lambda: owner
        try:
            with TestClient(app, raise_server_exceptions=False) as client:
                yield SimpleNamespace(
                    db=db,
                    client=client,
                    owner=owner,
                    admin=admin,
                    telegram_request=telegram_request,
                )
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)
            db.rollback()
            engine.dispose()
            telegram_request.assert_not_called()
            network_request.assert_not_called()


def count(db, model):
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def test_b06_action_routes_are_owner_only():
    write_routes = [
        route
        for route in router.routes
        if isinstance(route, APIRoute) and route.methods != {"GET"}
    ]
    assert {
        (route.path, frozenset(route.methods)) for route in write_routes
    } == {
        ("/payment/support/{ticket_id}/reply", frozenset({"POST"})),
        ("/payment/support/{ticket_id}/close", frozenset({"POST"})),
        ("/payment/support/{ticket_id}/reopen", frozenset({"POST"})),
    }
    for route in write_routes:
        assert require_owner in {
            dependency.call for dependency in route.dependant.dependencies
        }


def test_support_action_rejects_unauthenticated_request(support_api):
    app.dependency_overrides.pop(get_current_admin, None)
    response = support_api.client.post(
        "/api/v1/payment/support/41/reply",
        json=reply_body(),
    )
    assert response.status_code == 401
    assert count(support_api.db, TelegramAction) == 0
    assert count(support_api.db, AuditLog) == 0


@pytest.mark.parametrize("operation", ["reply", "close", "reopen"])
def test_support_actions_reject_admin_without_mutation(support_api, operation):
    if operation == "reopen":
        support_api.db.get(PaymentSupportTicket, 41).status = "closed"
        support_api.db.commit()
    app.dependency_overrides[get_current_admin] = lambda: support_api.admin
    body = reply_body() if operation == "reply" else action_body()
    response = support_api.client.post(
        f"/api/v1/payment/support/41/{operation}", json=body
    )
    assert response.status_code == 403
    assert count(support_api.db, TelegramAction) == 0
    assert count(support_api.db, AuditLog) == 0


def test_reply_queues_one_exact_target_action_and_replays(support_api):
    first = support_api.client.post(
        "/api/v1/payment/support/41/reply", json=reply_body()
    )
    assert first.status_code == 202, first.text
    data = first.json()["data"]
    assert data["replayed"] is False
    assert data["ticket"]["status"] == "open"
    assert data["action"]["action_type"] == "payment_support_reply"
    assert data["action"]["status"] == "planned"
    assert data["action"]["user_id"] == 1001
    assert data["action"]["chat_id"] == 1001
    assert data["action"]["payload"]["support_ticket_id"] == 41
    assert data["action"]["payload"]["target_user_id"] == 1001
    assert data["action"]["payload"]["worker_ready"] is True
    assert data["action"]["payload"]["execution_enabled"] is False
    assert first.json()["meta"]["telegram_api_called"] is False

    replay = support_api.client.post(
        "/api/v1/payment/support/41/reply", json=reply_body()
    )
    assert replay.status_code == 202
    assert replay.json()["data"]["replayed"] is True
    assert replay.json()["data"]["action"]["id"] == data["action"]["id"]
    assert count(support_api.db, TelegramAction) == 1
    assert support_api.db.get(PaymentSupportTicket, 42).status == "open"
    assert support_api.db.scalar(
        select(func.count()).select_from(AuditLog).where(
            AuditLog.action == "payment.support.reply.queue"
        )
    ) == 1


def test_same_reply_request_id_with_different_message_is_rejected(support_api):
    assert support_api.client.post(
        "/api/v1/payment/support/41/reply", json=reply_body()
    ).status_code == 202
    conflict = support_api.client.post(
        "/api/v1/payment/support/41/reply",
        json=reply_body(message="Isi berbeda."),
    )
    assert conflict.status_code == 409
    assert count(support_api.db, TelegramAction) == 1


def test_second_active_support_action_is_blocked(support_api):
    assert support_api.client.post(
        "/api/v1/payment/support/41/reply", json=reply_body()
    ).status_code == 202
    close = support_api.client.post(
        "/api/v1/payment/support/41/close",
        json=action_body("b06-close-while-reply"),
    )
    assert close.status_code == 409
    assert support_api.db.get(PaymentSupportTicket, 41).status == "open"
    assert count(support_api.db, TelegramAction) == 1


def test_close_and_reopen_lifecycle_are_replay_safe(support_api):
    close = support_api.client.post(
        "/api/v1/payment/support/41/close", json=action_body("b06-close-1")
    )
    assert close.status_code == 202, close.text
    close_data = close.json()["data"]
    assert close_data["ticket"]["status"] == "closed"
    assert close_data["action"]["action_type"] == "payment_support_close"
    assert close_data["action"]["payload"]["target_user_id"] == 1001

    repeat_close = support_api.client.post(
        "/api/v1/payment/support/41/close", json=action_body("b06-close-2")
    )
    assert repeat_close.status_code == 202
    assert repeat_close.json()["data"]["replayed"] is True
    assert count(support_api.db, TelegramAction) == 1

    action = support_api.db.scalars(select(TelegramAction)).one()
    action.status = "completed"
    support_api.db.commit()
    reopen = support_api.client.post(
        "/api/v1/payment/support/41/reopen", json=action_body("b06-reopen-1")
    )
    assert reopen.status_code == 200, reopen.text
    assert reopen.json()["data"]["ticket"]["status"] == "open"
    assert reopen.json()["data"]["action"] is None
    assert reopen.json()["data"]["replayed"] is False
    replay = support_api.client.post(
        "/api/v1/payment/support/41/reopen", json=action_body("b06-reopen-1")
    )
    assert replay.status_code == 200
    assert replay.json()["data"]["replayed"] is True
    audit_actions = set(support_api.db.scalars(select(AuditLog.action)).all())
    assert "payment.support.close" in audit_actions
    assert "payment.support.reopen" in audit_actions


@pytest.mark.parametrize(
    ("operation", "body"),
    [("reply", reply_body()), ("close", action_body()), ("reopen", action_body())],
)
def test_support_action_not_found(support_api, operation, body):
    response = support_api.client.post(
        f"/api/v1/payment/support/999/{operation}", json=body
    )
    assert response.status_code == 404


def test_invalid_transitions_are_rejected(support_api):
    ticket = support_api.db.get(PaymentSupportTicket, 41)
    ticket.status = "closed"
    support_api.db.commit()
    reply = support_api.client.post(
        "/api/v1/payment/support/41/reply", json=reply_body()
    )
    assert reply.status_code == 409
    ticket.status = "open"
    support_api.db.commit()
    reopen = support_api.client.post(
        "/api/v1/payment/support/41/reopen", json=action_body()
    )
    assert reopen.status_code == 409


def _processing_action(support_api, operation="reply"):
    path = f"/api/v1/payment/support/41/{operation}"
    body = reply_body() if operation == "reply" else action_body()
    response = support_api.client.post(path, json=body)
    assert response.status_code == 202
    action = support_api.db.get(TelegramAction, response.json()["data"]["action"]["id"])
    action.status = "processing"
    action.attempt_count = 1
    action.locked_by = "b06-worker"
    action.payload = {**action.payload, "execution_enabled": True}
    support_api.db.commit()
    return action


def test_reply_worker_sends_once_then_finalizes_ticket_and_action(support_api, monkeypatch):
    action = _processing_action(support_api)
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_live_execution",
        True,
    )
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_support_execution_enabled",
        True,
    )
    client = Mock()
    client.send_message.return_value = {"message_id": 7001, "chat": {"id": 1001}}
    result = execute_support_action(
        support_api.db,
        action_id=action.id,
        worker_name="b06-worker",
        client=client,
    )
    assert result["ticket_status"] == "replied"
    client.send_message.assert_called_once()
    assert client.send_message.call_args.kwargs["chat_id"] == 1001
    assert "Kami sedang membantu." in client.send_message.call_args.kwargs["text"]
    persisted = support_api.db.get(TelegramAction, action.id)
    assert persisted.status == "completed"
    assert persisted.payload["delivery_checkpoint"]["message_id"] == 7001
    assert persisted.locked_by is None
    assert support_api.db.get(PaymentSupportTicket, 41).status == "replied"


def test_close_worker_notifies_once_and_preserves_closed_state(support_api, monkeypatch):
    action = _processing_action(support_api, operation="close")
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_live_execution",
        True,
    )
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_support_execution_enabled",
        True,
    )
    client = Mock()
    client.send_message.return_value = {"message_id": 7002, "chat": {"id": 1001}}
    result = execute_support_action(
        support_api.db,
        action_id=action.id,
        worker_name="b06-worker",
        client=client,
    )
    assert result["ticket_status"] == "closed"
    assert support_api.db.get(PaymentSupportTicket, 41).status == "closed"
    assert support_api.db.get(PaymentSupportTicket, 42).status == "open"
    client.send_message.assert_called_once()


def test_existing_delivery_checkpoint_finalizes_without_resend(support_api, monkeypatch):
    action = _processing_action(support_api)
    action.payload = {
        **action.payload,
        "delivery_started_at": "2026-09-12T00:00:00+00:00",
        "delivery_checkpoint": {
            "recorded_at": "2026-09-12T00:00:01+00:00",
            "message_id": 7003,
            "chat_id": 1001,
        },
    }
    support_api.db.commit()
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_live_execution",
        True,
    )
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_support_execution_enabled",
        True,
    )
    client = Mock()
    result = execute_support_action(
        support_api.db,
        action_id=action.id,
        worker_name="b06-worker",
        client=client,
    )
    client.send_message.assert_not_called()
    assert result["ticket_status"] == "replied"
    assert support_api.db.get(TelegramAction, action.id).status == "completed"


def test_support_execution_gate_fails_before_telegram_call(support_api):
    action = _processing_action(support_api)
    client = Mock()
    with pytest.raises(Exception, match="TELEGRAM_LIVE_EXECUTION=false"):
        execute_support_action(
            support_api.db,
            action_id=action.id,
            worker_name="b06-worker",
            client=client,
        )
    client.send_message.assert_not_called()
    persisted = support_api.db.get(TelegramAction, action.id)
    assert persisted.status == "failed"
    assert persisted.result["ambiguous_delivery"] is False


def test_worker_rejects_cross_ticket_identity_without_telegram(support_api, monkeypatch):
    action = _processing_action(support_api)
    action.user_id = 1002
    action.chat_id = 1002
    support_api.db.commit()
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_live_execution",
        True,
    )
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_support_execution_enabled",
        True,
    )
    client = Mock()
    with pytest.raises(Exception, match="identity"):
        execute_support_action(
            support_api.db,
            action_id=action.id,
            worker_name="b06-worker",
            client=client,
        )
    client.send_message.assert_not_called()


def test_ambiguous_delivery_is_failed_and_generic_retry_is_blocked(support_api, monkeypatch):
    action = _processing_action(support_api)
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_live_execution",
        True,
    )
    monkeypatch.setattr(
        "app.services.payment_support_worker_service.settings.telegram_support_execution_enabled",
        True,
    )
    client = Mock()
    client.send_message.side_effect = RuntimeError("network ambiguity")
    with pytest.raises(PaymentSupportDeliveryAmbiguousError):
        execute_support_action(
            support_api.db,
            action_id=action.id,
            worker_name="b06-worker",
            client=client,
        )
    persisted = support_api.db.get(TelegramAction, action.id)
    assert persisted.status == "failed"
    assert persisted.result["ambiguous_delivery"] is True
    assert persisted.payload["delivery_started_at"]
    assert "delivery_checkpoint" not in persisted.payload
    assert support_api.db.get(PaymentSupportTicket, 41).status == "open"
    with pytest.raises(
        InvalidTelegramActionTransitionError,
        match="ambiguous Telegram delivery",
    ):
        ensure_failed_action_retry_is_safe(persisted)


def test_stale_pre_delivery_action_returns_to_planned(support_api):
    action = _processing_action(support_api)
    action.locked_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    support_api.db.commit()
    recovered = recover_stale_support_actions(
        support_api.db,
        worker_name="b06-recovery",
        stale_after_seconds=120,
    )
    support_api.db.commit()
    assert [row.id for row in recovered] == [action.id]
    persisted = support_api.db.get(TelegramAction, action.id)
    assert persisted.status == "planned"
    assert persisted.locked_by is None
    assert persisted.attempt_count == 1


def test_stale_started_delivery_fails_ambiguous_without_requeue(support_api):
    action = _processing_action(support_api)
    action.locked_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    action.payload = {
        **action.payload,
        "delivery_started_at": "2026-09-12T00:00:00+00:00",
    }
    support_api.db.commit()
    recover_stale_support_actions(
        support_api.db,
        worker_name="b06-recovery",
        stale_after_seconds=120,
    )
    support_api.db.commit()
    persisted = support_api.db.get(TelegramAction, action.id)
    assert persisted.status == "failed"
    assert persisted.result["ambiguous_delivery"] is True
    with pytest.raises(InvalidTelegramActionTransitionError):
        ensure_failed_action_retry_is_safe(persisted)
