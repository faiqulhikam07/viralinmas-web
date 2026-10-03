from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.models import AdminRole, AdminUser, AuditLog
from app.schemas.payment_transaction_decision import PaymentTransactionRejectRequest
from app.services import payment_transaction_decision_service as service


def tx(**overrides):
    values = {
        "id": 10,
        "user_id": 123456,
        "package_type": "single",
        "transaction_code": "TRX-10",
        "status": "pending",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def item(package_id=1):
    return SimpleNamespace(id=1, package_id=package_id)


def package(package_id=1, *, link="https://t.me/+static", group_id=None):
    return SimpleNamespace(id=package_id, link=link, group_id=group_id)


def context(**overrides):
    values = {
        "transaction": tx(),
        "items": [item()],
        "packages": [package()],
        "approve_action": None,
        "reject_action": None,
    }
    values.update(overrides)
    return service.TransactionDecisionContext(**values)


def owner():
    return AdminUser(
        id=7,
        username="owner",
        password_hash="x",
        role=AdminRole.OWNER,
        is_active=True,
    )


class FakeDb:
    def __init__(self):
        self.added = []
        self.commits = 0
        self.refreshes = 0
        self.rollbacks = 0

    def add(self, row):
        self.added.append(row)

    def commit(self):
        self.commits += 1

    def refresh(self, row):
        self.refreshes += 1

    def rollback(self):
        self.rollbacks += 1


def test_ready_standard_transaction_can_queue_both_decisions():
    readiness = service.build_readiness(context())
    assert readiness["can_approve"] is True
    assert readiness["can_reject"] is True
    assert readiness["approve_blockers"] == []
    assert readiness["reject_blockers"] == []


def test_approval_requires_stable_transaction_items():
    readiness = service.build_readiness(context(items=[], packages=[]))
    assert readiness["can_approve"] is False
    assert readiness["can_reject"] is True
    assert any("transaction_items kosong" in value for value in readiness["approve_blockers"])


def test_vs_transaction_is_not_approved_by_payment_web_flow():
    readiness = service.build_readiness(
        context(transaction=tx(package_type="vs"))
    )
    assert readiness["can_approve"] is False
    assert any("single/take_several/take_all" in value for value in readiness["approve_blockers"])


def test_existing_action_blocks_second_decision():
    action = SimpleNamespace(id=44, status="planned")
    readiness = service.build_readiness(context(approve_action=action))
    assert readiness["can_approve"] is False
    assert readiness["can_reject"] is False
    assert readiness["active_action_id"] == 44
    assert readiness["active_action_decision"] == "approve"


def test_reject_reason_is_trimmed_and_required():
    payload = PaymentTransactionRejectRequest(
        confirmation="REJECT",
        reason="  bukti tidak valid  ",
        owner_password="service-level-placeholder",
    )
    assert payload.reason == "bukti tidak valid"

    with pytest.raises(ValidationError):
        PaymentTransactionRejectRequest(
            confirmation="REJECT",
            reason="x",
            owner_password="service-level-placeholder",
        )


def test_queue_approve_is_worker_ready_but_dev_execution_locked(monkeypatch):
    db = FakeDb()
    fake_context = context()
    fake_action = SimpleNamespace(
        id=91,
        action_type="payment_transaction_approve",
        status="planned",
        payload={},
        user_id=123456,
    )
    captured = {}

    monkeypatch.setattr(service, "load_context", lambda *args, **kwargs: fake_context)
    monkeypatch.setattr(
        service,
        "enqueue_telegram_action",
        lambda db, **kwargs: captured.update(kwargs) or fake_action,
    )
    monkeypatch.setattr(service.settings, "app_env", "development")

    result = service.queue_transaction_decision(
        db=db,
        owner=owner(),
        transaction_id=10,
        decision="approve",
    )

    assert result is fake_action
    assert captured["action_type"] == "payment_transaction_approve"
    assert captured["payload"]["contract_version"] == 2
    assert captured["payload"]["execution_enabled"] is False
    assert captured["payload"]["worker_ready"] is True
    assert captured["payload"]["package_ids"] == [1]
    assert db.commits == 1
    assert db.refreshes == 1
    assert any(isinstance(row, AuditLog) for row in db.added)


def test_queue_reject_preserves_reason(monkeypatch):
    db = FakeDb()
    fake_context = context()
    fake_action = SimpleNamespace(
        id=92,
        action_type="payment_transaction_reject",
        status="planned",
        payload={},
        user_id=123456,
    )
    captured = {}

    monkeypatch.setattr(service, "load_context", lambda *args, **kwargs: fake_context)
    monkeypatch.setattr(
        service,
        "enqueue_telegram_action",
        lambda db, **kwargs: captured.update(kwargs) or fake_action,
    )

    service.queue_transaction_decision(
        db=db,
        owner=owner(),
        transaction_id=10,
        decision="reject",
        reason="bukti tidak valid",
    )

    assert captured["payload"]["decision"] == "reject"
    assert captured["payload"]["reason"] == "bukti tidak valid"


def test_queue_reject_blocked_when_transaction_not_pending(monkeypatch):
    db = FakeDb()
    fake_context = context(transaction=tx(status="approved"))
    monkeypatch.setattr(service, "load_context", lambda *args, **kwargs: fake_context)

    with pytest.raises(service.PaymentTransactionDecisionConflictError):
        service.queue_transaction_decision(
            db=db,
            owner=owner(),
            transaction_id=10,
            decision="reject",
            reason="duplikat",
        )
