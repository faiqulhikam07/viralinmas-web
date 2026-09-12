"""B07B disposable PostgreSQL locking and latest-state verification."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url


if os.getenv("B07_POSTGRES_TEST") != "1":
    pytest.skip(
        "B07 PostgreSQL tests require B07_POSTGRES_TEST=1",
        allow_module_level=True,
    )

url = make_url(os.getenv("DATABASE_URL", ""))
expected_port = int(os.getenv("B07_POSTGRES_TEST_PORT", "55437"))
errors: list[str] = []
if os.getenv("APP_ENV") != "test":
    errors.append("APP_ENV must be exactly test")
if url.drivername != "postgresql+psycopg":
    errors.append("DATABASE_URL must use postgresql+psycopg")
if (url.host, url.port, url.database, url.username) != (
    "127.0.0.1",
    expected_port,
    "viralinmas_b07_test",
    "viralinmas_b07",
):
    errors.append(
        "DATABASE_URL identity must be "
        f"viralinmas_b07@127.0.0.1:{expected_port}/viralinmas_b07_test"
    )
for flag in (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_TRANSACTION_STAGING_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
):
    if os.getenv(flag, "").strip().lower() not in {"0", "false", "no", "off"}:
        errors.append(f"{flag} must be explicitly false")
if errors:
    raise RuntimeError("Unsafe B07 PostgreSQL test environment: " + "; ".join(errors))


from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AdminRole,
    AdminUser,
    AuditLog,
    BotBlocklist,
    MemberLink,
    PaymentUser,
    TelegramAction,
    VipEntitlement,
    VipPackage,
)
from app.schemas.payment_membership_write import (  # noqa: E402
    MembershipRestoreRequest,
    MembershipRevokeRequest,
)
from app.services import telegram_membership_production_service as worker_service  # noqa: E402
from app.services.payment_membership_write_service import (  # noqa: E402
    NothingToRestoreError,
    NothingToRevokeError,
    RestoreBlockedError,
    restore_membership,
    revoke_membership,
)
from app.services.telegram_executor import TelegramExecutionResult  # noqa: E402


OWNER_ID = 9907
USER_ID = 990701
PACKAGE_ID = 99071
CHAT_ID = -100990701
PREFIX = "b07b-pg-"


class FakeExecutor:
    def __init__(self):
        self.calls = []

    def restore_membership(self, **kwargs):
        self.calls.append(("restore", kwargs))
        return TelegramExecutionResult(
            success=True,
            operation="unban_chat_member",
            execution_mode="test",
            telegram_api_called=True,
            message="ok",
            details={},
        )

    def revoke_membership(self, **kwargs):
        self.calls.append(("revoke", kwargs))
        return TelegramExecutionResult(
            success=True,
            operation="ban_chat_member",
            execution_mode="test",
            telegram_api_called=True,
            message="ok",
            details={},
        )


def _cleanup(db):
    db.execute(delete(AuditLog).where(AuditLog.admin_user_id == OWNER_ID))
    db.execute(delete(TelegramAction).where(TelegramAction.user_id == USER_ID))
    db.execute(delete(MemberLink).where(MemberLink.user_id == USER_ID))
    db.execute(delete(VipEntitlement).where(VipEntitlement.user_id == USER_ID))
    db.execute(delete(BotBlocklist).where(BotBlocklist.user_id == USER_ID))
    db.execute(delete(PaymentUser).where(PaymentUser.user_id == USER_ID))
    db.execute(delete(VipPackage).where(VipPackage.id == PACKAGE_ID))
    db.execute(delete(AdminUser).where(AdminUser.id == OWNER_ID))
    db.commit()


@pytest.fixture
def seeded():
    db = SessionLocal()
    _cleanup(db)
    db.add_all(
        [
            AdminUser(
                id=OWNER_ID,
                username="b07b-pg-owner",
                password_hash="local-test-only",
                role=AdminRole.OWNER,
                is_active=True,
            ),
            PaymentUser(user_id=USER_ID, first_name="B07B PostgreSQL User"),
            VipPackage(
                id=PACKAGE_ID,
                nama="B07B PostgreSQL Package",
                harga=1000,
                duration_days=30,
                group_id=CHAT_ID,
                is_visible=1,
            ),
        ]
    )
    db.commit()
    db.close()
    try:
        yield
    finally:
        cleanup = SessionLocal()
        try:
            _cleanup(cleanup)
        finally:
            cleanup.close()


def _add_entitlement(db, *, status="revoked", expires_at=None):
    entitlement = VipEntitlement(
        user_id=USER_ID,
        package_id=PACKAGE_ID,
        status=status,
        source="transaction",
        source_ref=PREFIX + "source",
        expires_at=expires_at,
    )
    db.add(entitlement)
    db.commit()
    return entitlement


def _add_planned_action(db, *, key, entitlement_id):
    action = TelegramAction(
        action_type="membership_restore",
        bot_key="payment",
        user_id=USER_ID,
        chat_id=CHAT_ID,
        package_id=PACKAGE_ID,
        membership_action="restore",
        status="planned",
        idempotency_key=PREFIX + key,
        payload={
            "environment": "production",
            "execution_enabled": True,
            "operation_id": key,
            "entitlement_ids": [entitlement_id],
            "member_link_ids": [],
        },
        created_by=OWNER_ID,
    )
    db.add(action)
    db.commit()
    return action


def test_postgres_concurrent_restore_creates_one_action(seeded):
    setup = SessionLocal()
    _add_entitlement(setup)
    setup.close()
    barrier = Barrier(2)

    def execute():
        db = SessionLocal()
        try:
            barrier.wait()
            restore_membership(
                db,
                owner=db.get(AdminUser, OWNER_ID),
                user_id=USER_ID,
                package_id=PACKAGE_ID,
                payload=MembershipRestoreRequest(
                    confirmation="RESTORE",
                    reason="B07B concurrent restore",
                ),
            )
            return "restored"
        except (NothingToRestoreError, RestoreBlockedError):
            return "blocked"
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: execute(), range(2)))

    assert sorted(outcomes) == ["blocked", "restored"]
    verify = SessionLocal()
    try:
        assert verify.scalar(
            select(func.count()).select_from(TelegramAction).where(
                TelegramAction.user_id == USER_ID
            )
        ) == 1
        assert verify.scalar(select(VipEntitlement.status)) == "active"
    finally:
        verify.close()


def test_postgres_restore_vs_revoke_serializes_latest_state(seeded):
    setup = SessionLocal()
    _add_entitlement(setup)
    setup.close()
    barrier = Barrier(2)

    def restore():
        db = SessionLocal()
        try:
            barrier.wait()
            restore_membership(
                db,
                owner=db.get(AdminUser, OWNER_ID),
                user_id=USER_ID,
                package_id=PACKAGE_ID,
                payload=MembershipRestoreRequest(
                    confirmation="RESTORE", reason="B07B restore race"
                ),
            )
            return "restore"
        except (NothingToRestoreError, RestoreBlockedError):
            return "restore-blocked"
        finally:
            db.close()

    def revoke():
        db = SessionLocal()
        try:
            barrier.wait()
            revoke_membership(
                db,
                owner=db.get(AdminUser, OWNER_ID),
                user_id=USER_ID,
                package_id=PACKAGE_ID,
                payload=MembershipRevokeRequest(
                    confirmation="REVOKE", reason="B07B revoke race"
                ),
            )
            return "revoke"
        except NothingToRevokeError:
            return "revoke-blocked"
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [pool.submit(restore), pool.submit(revoke)]
        outcomes = [future.result() for future in outcomes]

    verify = SessionLocal()
    try:
        actions = list(
            verify.scalars(
                select(TelegramAction)
                .where(TelegramAction.user_id == USER_ID)
                .order_by(TelegramAction.id)
            ).all()
        )
        assert 1 <= len(actions) <= 2
        expected_status = (
            "active" if actions[-1].action_type == "membership_restore" else "revoked"
        )
        assert verify.scalar(select(VipEntitlement.status)) == expected_status
        assert set(outcomes) & {"restore", "revoke"}
    finally:
        verify.close()


def test_postgres_expiry_from_second_session_cancels_before_executor(
    seeded, monkeypatch
):
    setup = SessionLocal()
    entitlement = _add_entitlement(
        setup,
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(days=1),
    )
    action = _add_planned_action(
        setup, key="expiry-second-session", entitlement_id=entitlement.id
    )
    claimed = worker_service.claim_next_production_membership_action(
        setup, worker_name="b07b-pg-expiry"
    )
    assert claimed.id == action.id
    setup.commit()
    setup.close()

    mutation = SessionLocal()
    mutation.get(VipEntitlement, entitlement.id).expires_at = (
        datetime.now(timezone.utc) - timedelta(seconds=1)
    )
    mutation.commit()
    mutation.close()

    monkeypatch.setattr(
        worker_service,
        "settings",
        SimpleNamespace(
            app_env="production",
            telegram_live_execution=True,
            telegram_membership_execution_enabled=True,
        ),
    )
    executor = FakeExecutor()
    worker = SessionLocal()
    try:
        result = worker_service.execute_claimed_production_membership_action(
            worker,
            action_id=action.id,
            worker_name="b07b-pg-expiry",
            executor=executor,
        )
        assert result["action_status"] == "cancelled"
        assert executor.calls == []
    finally:
        worker.close()


def test_postgres_same_action_is_claimed_once(seeded):
    setup = SessionLocal()
    entitlement = _add_entitlement(setup, status="active")
    _add_planned_action(setup, key="single-claim", entitlement_id=entitlement.id)
    setup.close()
    barrier = Barrier(2)

    def claim(worker_name):
        db = SessionLocal()
        try:
            barrier.wait()
            action = worker_service.claim_next_production_membership_action(
                db, worker_name=worker_name
            )
            action_id = action.id if action is not None else None
            db.commit()
            return action_id
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(claim, ("b07b-claim-a", "b07b-claim-b")))

    assert sum(item is not None for item in claimed) == 1


def test_postgres_workers_claim_separate_actions(seeded):
    setup = SessionLocal()
    entitlement = _add_entitlement(setup, status="active")
    first = _add_planned_action(setup, key="separate-a", entitlement_id=entitlement.id)
    second = _add_planned_action(setup, key="separate-b", entitlement_id=entitlement.id)
    setup.close()
    barrier = Barrier(2)

    def claim(worker_name):
        db = SessionLocal()
        try:
            barrier.wait()
            action = worker_service.claim_next_production_membership_action(
                db, worker_name=worker_name
            )
            action_id = action.id if action is not None else None
            db.commit()
            return action_id
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed = list(pool.map(claim, ("b07b-separate-a", "b07b-separate-b")))

    assert sorted(claimed) == sorted([first.id, second.id])
