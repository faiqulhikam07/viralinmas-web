"""HTTP/RBAC + real local SQL transactions; no PostgreSQL or Telegram E2E claim."""
from copy import deepcopy
from datetime import datetime, timezone
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

import pytest
import httpx
from fastapi.testclient import TestClient
from sqlalchemy import JSON, MetaData, create_engine, event, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.session import get_current_admin
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt, AdminRole, AdminUser, AuditLog, PaymentTransaction,
    TelegramAction,
)
from app.services.telegram_api_client import TelegramApiClient
from app.services.telegram_worker_service import MAX_TELEGRAM_ACTION_ATTEMPTS


URL = "/api/v1/telegram-actions/99/transaction-recovery"


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


def recovery_request(resolution="DELIVERED"):
    body = {
        "confirmation": "RECOVER",
        "resolution": resolution,
        "reason": "  Owner memverifikasi delivery  ",
        "owner_password": OWNER_PASSWORD,
    }
    if resolution == "DELIVERED":
        body.update(telegram_message_id=456, telegram_chat_id=123)
    return body


def snapshot(db):
    # Read back all persisted columns, including lock/delivery markers and promo.
    return deepcopy([
        dict(db.execute(select(model.__table__)).mappings().one())
        for model in (TelegramAction, PaymentTransaction)
    ])


@pytest.fixture
def recovery_api(monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite://", connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    # Adapt copies of table definitions only. The production JSONB model remains intact.
    metadata = MetaData()
    for model in (
        AdminUser, AuditLog, PaymentTransaction, TelegramAction,
        AdminLoginAttempt,
    ):
        table = model.__table__.to_metadata(metadata)
        for column in table.columns:
            if isinstance(column.type, JSONB):
                column.type = JSON()
        if model is TelegramAction:
            table.c.payload.server_default = None
    metadata.create_all(engine)

    telegram_request = Mock(side_effect=AssertionError("Telegram calls forbidden in API tests"))
    monkeypatch.setattr(TelegramApiClient, "_request", telegram_request)
    # Block outbound HTTP while allowing Windows asyncio's internal socket pair.
    network_request = Mock(side_effect=AssertionError("HTTP network forbidden in API tests"))
    async_network_request = AsyncMock(side_effect=AssertionError("HTTP network forbidden in API tests"))
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", network_request)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", async_network_request)

    previous_overrides = app.dependency_overrides.copy()
    with Session(engine) as db:
        owner = AdminUser(id=7, username="recovery-owner",
                          password_hash=OWNER_PASSWORD_HASH,
                          role=AdminRole.OWNER, is_active=True)
        admin = AdminUser(id=8, username="recovery-admin", password_hash="fake_hash",
                          role=AdminRole.ADMIN, is_active=True)
        tx = PaymentTransaction(id=10, user_id=123, transaction_code="TRX-10",
                                status="processing", package_type="single", promo_used="TEST")
        action = TelegramAction(
            id=99, user_id=123, bot_key="payment", created_by=7,
            action_type="payment_transaction_approve", status="failed", attempt_count=1,
            idempotency_key="recovery-api-99", last_error="Ambiguous test delivery",
            processed_at=datetime.now(timezone.utc),
            payload={
                "contract_version": 2, "transaction_id": 10, "transaction_code": "TRX-10",
                "decision": "approve", "package_ids": [5],
                # Synthetic action contract; runtime remains APP_ENV=test and non-live.
                "environment": "production", "execution_enabled": True, "worker_ready": True,
                "delivery_started_at": "2026-09-10T10:00:00+00:00",
            },
            result={"ambiguous_delivery": True, "telegram_api_called": True},
        )
        db.add_all([owner, admin, tx, action])
        db.commit()
        app.dependency_overrides[get_db] = lambda: db
        # Keep the actual require_owner dependency; authentication is stubbed for roles.
        app.dependency_overrides[get_current_admin] = lambda: owner
        try:
            with TestClient(app, raise_server_exceptions=False) as client:
                yield SimpleNamespace(db=db, engine=engine, client=client, owner=owner,
                                      admin=admin, action=action, tx=tx)
        finally:
            app.dependency_overrides.clear()
            app.dependency_overrides.update(previous_overrides)
            db.rollback()
            engine.dispose()
            telegram_request.assert_not_called()
            network_request.assert_not_called()
            async_network_request.assert_not_called()


def assert_unchanged(fixture, before):
    fixture.db.expire_all()
    assert snapshot(fixture.db) == before
    assert fixture.db.scalars(select(AuditLog)).all() == []


def test_unauthenticated_is_rejected_without_mutation(recovery_api):
    f = recovery_api
    del app.dependency_overrides[get_current_admin]
    before = snapshot(f.db)
    response = f.client.post(URL, json=recovery_request())
    assert response.status_code == 401
    assert_unchanged(f, before)


def test_admin_is_rejected_by_real_owner_guard_without_mutation(recovery_api):
    f = recovery_api
    app.dependency_overrides[get_current_admin] = lambda: f.admin
    before = snapshot(f.db)
    response = f.client.post(URL, json=recovery_request())
    assert response.status_code == 403
    assert_unchanged(f, before)


@pytest.mark.parametrize("decision", ["approve", "reject"])
@pytest.mark.parametrize("resolution", ["DELIVERED", "NOT_DELIVERED"])
def test_owner_recovery_commits_state_and_audit(recovery_api, decision, resolution):
    f = recovery_api
    if decision == "reject":
        f.action.action_type = "payment_transaction_reject"
        f.action.payload = {**f.action.payload, "decision": "reject",
                            "decision_finalized": True, "promo_released": True}
        f.tx.status = "rejected"
    if resolution == "DELIVERED":
        f.action.attempt_count = MAX_TELEGRAM_ACTION_ATTEMPTS
    f.db.commit()
    response = f.client.post(URL, json=recovery_request(resolution))
    assert response.status_code == 200, response.text
    assert response.json()["success"] is True
    assert response.json()["data"]["status"] == "planned"
    # A separate Session confirms durable commit, not just changes to Python objects.
    with Session(f.engine) as persisted:
        action = persisted.get(TelegramAction, 99)
        tx = persisted.get(PaymentTransaction, 10)
        assert action.status == "planned"
        assert action.result is None
        assert action.last_error is None
        assert action.processed_at is None
        assert action.locked_at is None and action.locked_by is None
        assert action.next_attempt_at is None
        assert tx.promo_used == "TEST"
        if resolution == "DELIVERED":
            assert action.attempt_count == MAX_TELEGRAM_ACTION_ATTEMPTS
            assert action.payload["manual_finalization_pending"] is True
            checkpoint = action.payload["delivery_checkpoint"]
            assert checkpoint["message_id"] == 456 and checkpoint["chat_id"] == 123
            assert checkpoint["manual_recovery"] is True
            assert tx.status == ("processing" if decision == "approve" else "rejected")
        else:
            assert action.attempt_count == 1
            assert "delivery_started_at" not in action.payload
            assert "delivery_checkpoint" not in action.payload
            assert "manual_finalization_pending" not in action.payload
            assert tx.status == ("pending" if decision == "approve" else "rejected")
        if decision == "reject":
            assert action.payload["decision_finalized"] is True
            assert action.payload["promo_released"] is True
        history = action.payload["manual_recovery_history"]
        assert len(history) == 1
        assert history[0]["recovered_by"] == 7
        assert history[0]["resolution"] == resolution
        assert history[0]["reason"] == "Owner memverifikasi delivery"
        assert action.payload["manual_recovery_last"]["resolution"] == resolution
        audit = persisted.scalars(select(AuditLog)).one()
        assert audit.admin_user_id == 7
        assert audit.action == "payment.transaction.manual_recovery"
        assert audit.resource_type == "telegram_action"
        assert audit.resource_id == "99"
        assert audit.details["telegram_action_id"] == 99
        assert audit.details["action_type"] == f"payment_transaction_{decision}"
        assert audit.details["resolution"] == resolution
        assert audit.details["reason"] == "Owner memverifikasi delivery"
        assert audit.details["telegram_api_called"] is False


@pytest.mark.parametrize("changes", [
    {"confirmation": "RETRY"}, {"confirmation": "recover"}, {"confirmation": None},
    {"resolution": "UNKNOWN"}, {"reason": ""}, {"reason": "   "},
    {"reason": " a "}, {"reason": "a" * 501}, {"reason": None},
    {"telegram_message_id": None}, {"telegram_chat_id": None},
    {"telegram_message_id": 0}, {"telegram_message_id": -1},
    {"telegram_message_id": True}, {"telegram_message_id": "456"},
    {"telegram_message_id": 456.0}, {"telegram_chat_id": 0},
    {"telegram_chat_id": -123}, {"telegram_chat_id": True},
    {"telegram_chat_id": "123"}, {"telegram_chat_id": 123.0},
])
def test_invalid_request_returns_422_without_mutation(recovery_api, changes):
    f = recovery_api
    before = snapshot(f.db)
    response = f.client.post(URL, json={**recovery_request(), **changes})
    assert response.status_code == 422, response.text
    assert_unchanged(f, before)


@pytest.mark.parametrize("field", ["confirmation", "resolution", "reason",
                                   "telegram_message_id", "telegram_chat_id"])
def test_missing_required_request_field(recovery_api, field):
    f = recovery_api
    body = recovery_request()
    body.pop(field)
    before = snapshot(f.db)
    assert f.client.post(URL, json=body).status_code == 422
    assert_unchanged(f, before)


@pytest.mark.parametrize("conflict", [
    "missing_action", "wrong_recipient", "retry_cap", "completed_action",
    "not_ambiguous", "existing_checkpoint", "wrong_contract", "wrong_decision",
    "wrong_transaction_user", "wrong_transaction_code", "approved_transaction",
    "missing_transaction",
])
def test_recovery_conflicts_return_409_without_mutation(recovery_api, conflict):
    f = recovery_api
    body = recovery_request()
    url = URL
    if conflict == "missing_action":
        url = URL.replace("99", "999")
    elif conflict == "wrong_recipient":
        body["telegram_chat_id"] = 999
    elif conflict == "retry_cap":
        f.action.attempt_count = MAX_TELEGRAM_ACTION_ATTEMPTS
        body = recovery_request("NOT_DELIVERED")
    elif conflict == "completed_action":
        f.action.status = "completed"
    elif conflict == "not_ambiguous":
        f.action.result = None
        f.action.payload = {k: v for k, v in f.action.payload.items() if k != "delivery_started_at"}
    elif conflict == "existing_checkpoint":
        f.action.payload = {**f.action.payload, "delivery_checkpoint": {"message_id": 456, "chat_id": 123}}
        body = recovery_request("NOT_DELIVERED")
    elif conflict == "wrong_contract":
        f.action.payload = {**f.action.payload, "contract_version": 1}
    elif conflict == "wrong_decision":
        f.action.payload = {**f.action.payload, "decision": "reject"}
    elif conflict == "wrong_transaction_user":
        f.tx.user_id = 999
    elif conflict == "wrong_transaction_code":
        f.tx.transaction_code = "OTHER"
    elif conflict == "approved_transaction":
        f.tx.status = "approved"
    elif conflict == "missing_transaction":
        f.action.payload = {**f.action.payload, "transaction_id": 999}
    f.db.commit()
    before = snapshot(f.db)
    response = f.client.post(url, json=body)
    assert response.status_code == 409, response.text
    assert_unchanged(f, before)


def test_repeated_recovery_is_conflict_with_only_one_audit(recovery_api):
    f = recovery_api
    assert f.client.post(URL, json=recovery_request()).status_code == 200
    before = snapshot(f.db)
    assert f.client.post(URL, json=recovery_request()).status_code == 409
    f.db.expire_all()
    assert snapshot(f.db) == before
    assert len(f.db.scalars(select(AuditLog)).all()) == 1


@pytest.mark.parametrize("resolution", ["DELIVERED", "NOT_DELIVERED"])
def test_audit_insert_failure_rolls_back_already_flushed_recovery(recovery_api, resolution):
    f = recovery_api
    before = snapshot(f.db)
    observed = []

    def reject_audit_insert(connection, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("INSERT INTO AUDIT_LOGS"):
            # Prove the recovery UPDATEs reached the DB before the actual INSERT fails.
            observed.append(connection.execute(text("SELECT status FROM telegram_actions WHERE id=99")).scalar_one())
            observed.append(connection.execute(text("SELECT status FROM transactions WHERE id=10")).scalar_one())
            raise RuntimeError("Injected audit storage failure")

    event.listen(f.engine, "before_cursor_execute", reject_audit_insert)
    try:
        response = f.client.post(URL, json=recovery_request(resolution))
    finally:
        event.remove(f.engine, "before_cursor_execute", reject_audit_insert)
    assert response.status_code == 500
    assert observed == ["planned", "processing" if resolution == "DELIVERED" else "pending"]
    assert_unchanged(f, before)
    with Session(f.engine) as persisted:
        assert snapshot(persisted) == before
        assert persisted.scalars(select(AuditLog)).all() == []
