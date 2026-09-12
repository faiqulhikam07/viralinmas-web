"""B07B membership worker latest-state and delivery safety tests."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import BigInteger, Integer, JSON, MetaData, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    BotBlocklist,
    MemberLink,
    TelegramAction,
    VipEntitlement,
    VipPackage,
)
from app.services import telegram_membership_production_service as service
from app.services.telegram_executor import TelegramExecutionResult
from app.services.telegram_worker_service import (
    InvalidTelegramActionTransitionError,
    ensure_failed_action_retry_is_safe,
)


MODELS = (
    AdminUser,
    VipPackage,
    VipEntitlement,
    MemberLink,
    BotBlocklist,
    TelegramAction,
    AuditLog,
)
WORKER = "b07b-worker"
USER_ID = 7001
PACKAGE_ID = 71
CHAT_ID = -1007001


class FakeExecutor:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def _execute(self, operation, kwargs):
        self.calls.append((operation, kwargs))
        if self.error is not None:
            raise self.error
        return TelegramExecutionResult(
            success=True,
            operation=operation,
            execution_mode="test",
            telegram_api_called=True,
            message="ok",
            details={},
        )

    def restore_membership(self, **kwargs):
        return self._execute("unban_chat_member", kwargs)

    def revoke_membership(self, **kwargs):
        return self._execute("ban_chat_member", kwargs)


@pytest.fixture
def membership_db(monkeypatch):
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
    metadata.create_all(engine)
    db = Session(engine, expire_on_commit=False)
    db.add_all(
        [
            AdminUser(
                id=7,
                username="b07b-owner",
                password_hash="test-only",
                role=AdminRole.OWNER,
                is_active=True,
            ),
            VipPackage(
                id=PACKAGE_ID,
                nama="B07B Package",
                harga=1000,
                duration_days=30,
                group_id=CHAT_ID,
            ),
        ]
    )
    db.commit()
    monkeypatch.setattr(
        service,
        "settings",
        SimpleNamespace(
            app_env="production",
            telegram_live_execution=True,
            telegram_membership_execution_enabled=True,
        ),
    )
    try:
        yield db
    finally:
        db.close()


def seed_action(db, action_type, *, entitlement_status, expires_at=None):
    membership_action = "restore" if action_type == "membership_restore" else "revoke"
    entitlement = VipEntitlement(
        id=711,
        user_id=USER_ID,
        package_id=PACKAGE_ID,
        status=entitlement_status,
        source="transaction",
        source_ref="B07B",
        expires_at=expires_at,
    )
    action = TelegramAction(
        id=712,
        action_type=action_type,
        bot_key="payment",
        user_id=USER_ID,
        chat_id=CHAT_ID,
        package_id=PACKAGE_ID,
        membership_action=membership_action,
        status="processing",
        attempt_count=1,
        locked_by=WORKER,
        locked_at=datetime.now(timezone.utc),
        idempotency_key=f"b07b:{action_type}",
        payload={
            "environment": "production",
            "execution_enabled": True,
            "operation_id": "b07b-operation",
            "entitlement_ids": [711],
            "member_link_ids": [],
        },
        created_by=7,
    )
    db.add_all([entitlement, action])
    db.commit()
    return entitlement, action


def execute(db, action, executor):
    return service.execute_claimed_production_membership_action(
        db,
        action_id=action.id,
        worker_name=WORKER,
        executor=executor,
    )


def test_stale_restore_does_not_call_telegram(membership_db):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="revoked",
    )
    executor = FakeExecutor()

    result = execute(membership_db, action, executor)

    assert result["action_status"] == "cancelled"
    assert executor.calls == []


def test_stale_revoke_does_not_call_telegram(membership_db):
    _, action = seed_action(
        membership_db,
        "membership_revoke",
        entitlement_status="active",
    )
    executor = FakeExecutor()

    result = execute(membership_db, action, executor)

    assert result["action_status"] == "cancelled"
    assert executor.calls == []


def test_expired_restore_does_not_call_telegram(membership_db):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="active",
        expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
    )
    executor = FakeExecutor()

    result = execute(membership_db, action, executor)

    assert result["action_status"] == "cancelled"
    assert "kedaluwarsa" in result["reason"]
    assert executor.calls == []


def test_blocklisted_after_enqueue_restore_does_not_call_telegram(membership_db):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="active",
    )
    membership_db.add(
        BotBlocklist(
            user_id=USER_ID,
            username_snapshot="blocked",
            reason="B07B test",
            is_blocked=True,
        )
    )
    membership_db.commit()
    executor = FakeExecutor()

    result = execute(membership_db, action, executor)

    assert result["action_status"] == "cancelled"
    assert "blocklist" in result["reason"].lower()
    assert executor.calls == []


def test_member_link_drift_cancels_restore_before_telegram(membership_db):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="active",
    )
    member_link = MemberLink(
        id=713,
        user_id=USER_ID,
        package_id=PACKAGE_ID,
        chat_id=CHAT_ID,
        status="Dihapus",
    )
    membership_db.add(member_link)
    action.payload = {**action.payload, "member_link_ids": [member_link.id]}
    membership_db.commit()
    executor = FakeExecutor()

    result = execute(membership_db, action, executor)

    assert result["action_status"] == "cancelled"
    assert "member link" in result["reason"].lower()
    assert executor.calls == []


@pytest.mark.parametrize("new_group_id", [-1007002, None, 0])
def test_group_target_drift_fails_closed(membership_db, new_group_id):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="active",
    )
    package = membership_db.get(VipPackage, PACKAGE_ID)
    package.group_id = new_group_id
    membership_db.commit()
    executor = FakeExecutor()

    result = execute(membership_db, action, executor)

    assert result["action_status"] == "cancelled"
    assert executor.calls == []


@pytest.mark.parametrize(
    ("action_type", "entitlement_status", "operation"),
    [
        ("membership_restore", "active", "unban_chat_member"),
        ("membership_revoke", "revoked", "ban_chat_member"),
    ],
)
def test_valid_membership_action_executes_once(
    membership_db,
    action_type,
    entitlement_status,
    operation,
):
    _, action = seed_action(
        membership_db,
        action_type,
        entitlement_status=entitlement_status,
    )
    executor = FakeExecutor()

    result = execute(membership_db, action, executor)

    assert result["action_status"] == "completed"
    assert [item[0] for item in executor.calls] == [operation]
    persisted = membership_db.get(TelegramAction, action.id)
    assert persisted.status == "completed"
    assert persisted.payload["delivery_started_at"]
    assert persisted.payload["delivery_checkpoint"]["chat_id"] == CHAT_ID


def test_ambiguous_delivery_is_failed_and_retry_blocked(membership_db):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="active",
    )
    executor = FakeExecutor(RuntimeError("network ambiguity"))

    with pytest.raises(service.MembershipDeliveryAmbiguousError):
        execute(membership_db, action, executor)

    persisted = membership_db.get(TelegramAction, action.id)
    assert persisted.status == "failed"
    assert persisted.result["ambiguous_delivery"] is True
    assert persisted.payload["delivery_started_at"]
    assert "delivery_checkpoint" not in persisted.payload
    with pytest.raises(InvalidTelegramActionTransitionError):
        ensure_failed_action_retry_is_safe(persisted)


def test_checkpoint_failure_after_delivery_is_ambiguous(
    membership_db, monkeypatch
):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="active",
    )
    executor = FakeExecutor()

    def fail_checkpoint(*args, **kwargs):
        raise RuntimeError("checkpoint persistence failed")

    monkeypatch.setattr(service, "complete_processing_action", fail_checkpoint)

    with pytest.raises(service.MembershipDeliveryAmbiguousError):
        execute(membership_db, action, executor)

    assert len(executor.calls) == 1
    persisted = membership_db.get(TelegramAction, action.id)
    assert persisted.status == "failed"
    assert persisted.result["ambiguous_delivery"] is True
    assert persisted.payload["delivery_started_at"]
    assert "delivery_checkpoint" not in persisted.payload


def test_stale_started_delivery_is_not_requeued(membership_db):
    _, action = seed_action(
        membership_db,
        "membership_restore",
        entitlement_status="active",
    )
    action.locked_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    action.payload = {
        **action.payload,
        "delivery_started_at": "2026-09-13T00:00:00+00:00",
    }
    membership_db.commit()

    recovered = service.recover_stale_production_membership_actions(
        membership_db,
        worker_name="b07b-recovery",
        stale_after_seconds=120,
    )
    membership_db.commit()

    assert [item.id for item in recovered] == [action.id]
    persisted = membership_db.get(TelegramAction, action.id)
    assert persisted.status == "failed"
    assert persisted.result["ambiguous_delivery"] is True
    assert persisted.locked_by is None
