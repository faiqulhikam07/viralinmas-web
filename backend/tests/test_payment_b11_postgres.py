"""B11 payment PostgreSQL concurrency integration tests.

Gated behind B11_POSTGRES_TEST=1.  Uses a dedicated disposable PostgreSQL
database; all Telegram execution flags must be off.

Covers only B11-specific claim concurrency:

  - one action claimed by exactly one of two sessions
  - two eligible actions claimed by two sessions without collision
  - one claim → canonical execution → exactly-once finalization

Membership PostgreSQL coverage lives in
test_payment_membership_worker_postgres.py (B07B) and is intentionally
not duplicated here.
"""

import os
from unittest.mock import MagicMock

import pytest
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url


if os.getenv("B11_POSTGRES_TEST") != "1":
    pytest.skip(
        "B11 PostgreSQL tests require B11_POSTGRES_TEST=1",
        allow_module_level=True,
    )

_guard_errors: list[str] = []
if os.getenv("APP_ENV") != "test":
    _guard_errors.append("APP_ENV must be exactly 'test'.")

try:
    _url = make_url(os.getenv("DATABASE_URL", ""))
except Exception as exc:
    raise RuntimeError("B11 safety guard rejected invalid DATABASE_URL.") from exc

if not _url.drivername.startswith("postgresql"):
    _guard_errors.append("DATABASE_URL dialect must be PostgreSQL.")
if _url.host not in {"localhost", "127.0.0.1"}:
    _guard_errors.append("DATABASE_URL host must be localhost or 127.0.0.1.")
if _url.database != "viralinmas_b11_test":
    _guard_errors.append("DATABASE_URL database must be viralinmas_b11_test.")
if _url.username != "viralinmas_b11":
    _guard_errors.append("DATABASE_URL username must be exactly viralinmas_b11.")

for _flag in (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
):
    _value = os.getenv(_flag)
    if _value is None or _value.strip().lower() not in {"0", "false", "no", "off"}:
        _guard_errors.append(f"{_flag} must be explicitly false.")

if _guard_errors:
    raise RuntimeError(
        "Unsafe B11 PostgreSQL test environment:\n- " + "\n- ".join(_guard_errors)
    )

from app.db.session import SessionLocal
from app.models import (
    AuditLog,
    PaymentTransaction,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.services import payment_transaction_worker_service as tx_service


PREFIX = "b11c-"
USER_ID = 9111001
GROUP_ID = -100911


def _fake_client(*, fail=False, message_id=911101):
    client = MagicMock()
    if fail:
        client.send_message.side_effect = RuntimeError("Simulated Telegram failure")
    else:
        client.send_message.return_value = {
            "message_id": message_id,
            "chat": {"id": USER_ID},
        }
    return client


def _package(db, *, suffix: str, static_link: str = "https://t.me/+b11c-static"):
    package = VipPackage(
        nama=f"{PREFIX}{suffix}",
        harga=50000,
        duration_days=None,
        group_id=GROUP_ID,
        link=static_link,
        is_visible=1,
    )
    db.add(package)
    db.flush()
    return package


def _approval(db, *, code: str, package: VipPackage, user_id: int = USER_ID):
    transaction = PaymentTransaction(
        user_id=user_id,
        package_type="single",
        package_label="B11C Test",
        harga_bayar=50000,
        status="pending",
        transaction_code=code,
        source="self_service",
    )
    db.add(transaction)
    db.flush()
    db.add(
        TransactionItem(
            transaction_code=code,
            package_id=package.id,
            package_name_snapshot=package.nama or "B11C",
            package_price_snapshot=package.harga,
        )
    )
    db.flush()
    action = TelegramAction(
        action_type="payment_transaction_approve",
        bot_key="payment",
        user_id=user_id,
        chat_id=user_id,
        status="planned",
        attempt_count=0,
        idempotency_key=f"{PREFIX}approve-{code}",
        payload={
            "contract_version": 2,
            "transaction_id": transaction.id,
            "transaction_code": code,
            "decision": "approve",
            "environment": "production",
            "execution_enabled": True,
            "worker_ready": True,
            "package_ids": [package.id],
        },
    )
    db.add(action)
    db.flush()
    return transaction, action


def _cleanup(db):
    transaction_ids = list(
        db.scalars(
            select(PaymentTransaction.id).where(
                PaymentTransaction.transaction_code.like("B11C-%")
            )
        ).all()
    )
    if transaction_ids:
        db.execute(
            delete(AuditLog).where(
                AuditLog.resource_type == "payment_transaction",
                AuditLog.resource_id.in_([str(value) for value in transaction_ids]),
            )
        )
    db.execute(
        delete(VipEntitlement).where(VipEntitlement.source_ref.like("B11C-%"))
    )
    db.execute(
        delete(TelegramAction).where(TelegramAction.idempotency_key.like(PREFIX + "%"))
    )
    db.execute(
        delete(TransactionItem).where(TransactionItem.transaction_code.like("B11C-%"))
    )
    db.execute(
        delete(PaymentTransaction).where(
            PaymentTransaction.transaction_code.like("B11C-%")
        )
    )
    db.execute(delete(VipPackage).where(VipPackage.nama.like(PREFIX + "%")))
    db.commit()


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        _cleanup(session)
        yield session
    finally:
        session.rollback()
        _cleanup(session)
        session.close()


def test_b11c_pg_single_action_two_sessions_only_one_claims(db):
    """One eligible action: exactly one session claims it.  The second
    session cannot claim it (SKIP LOCKED + status transition)."""
    package = _package(db, suffix="single-claim")
    transaction, action = _approval(db, code="B11C-SINGLE", package=package)
    db.commit()

    # Session A claims and commits (production claim boundary).
    session_a = SessionLocal()
    claimed_a = tx_service.claim_next_production_transaction_action(
        session_a, worker_name="b11c-worker-a"
    )
    assert claimed_a is not None
    assert claimed_a.id == action.id
    session_a.commit()
    session_a.close()

    # Session B: same action is no longer eligible.
    session_b = SessionLocal()
    try:
        claimed_b = tx_service.claim_next_production_transaction_action(
            session_b, worker_name="b11c-worker-b"
        )
        assert claimed_b is None
    finally:
        session_b.rollback()
        session_b.close()

    # Fresh session verifies persisted state.
    fresh = SessionLocal()
    try:
        persisted = fresh.get(TelegramAction, action.id)
        assert persisted is not None
        assert persisted.status == "processing"
        assert persisted.locked_by == "b11c-worker-a"
        assert fresh.get(PaymentTransaction, transaction.id).status == "pending"
    finally:
        fresh.rollback()
        fresh.close()


def test_b11c_pg_two_actions_two_sessions_no_collision(db):
    """Two eligible actions (distinct users) are claimed by two workers
    without collision.  Uses distinct users because production enforces
    at most one active transaction per user
    (ux_transactions_one_active_per_user)."""
    package = _package(db, suffix="two-claim")
    transaction_a, action_a = _approval(
        db, code="B11C-TWO-A", package=package, user_id=USER_ID
    )
    transaction_b, action_b = _approval(
        db, code="B11C-TWO-B", package=package, user_id=USER_ID + 1
    )
    db.commit()

    # Two workers claim concurrently; SKIP LOCKED routes each to a
    # distinct eligible action.
    session_a = SessionLocal()
    session_b = SessionLocal()
    try:
        claimed_a = tx_service.claim_next_production_transaction_action(
            session_a, worker_name="b11c-worker-a"
        )
        claimed_b = tx_service.claim_next_production_transaction_action(
            session_b, worker_name="b11c-worker-b"
        )

        assert claimed_a is not None
        assert claimed_b is not None
        assert claimed_a.id == action_a.id
        assert claimed_b.id == action_b.id
        session_a.commit()
        session_b.commit()
    finally:
        session_b.rollback()
        session_b.close()
        session_a.rollback()
        session_a.close()

    # Fresh session verifies both claims persisted without collision.
    fresh = SessionLocal()
    try:
        assert fresh.get(TelegramAction, action_a.id).status == "processing"
        assert fresh.get(TelegramAction, action_a.id).locked_by == "b11c-worker-a"
        assert fresh.get(TelegramAction, action_b.id).status == "processing"
        assert fresh.get(TelegramAction, action_b.id).locked_by == "b11c-worker-b"
        assert fresh.get(PaymentTransaction, transaction_a.id).status == "pending"
        assert fresh.get(PaymentTransaction, transaction_b.id).status == "pending"
    finally:
        fresh.rollback()
        fresh.close()


def test_b11c_pg_concurrent_claim_then_execute_exactly_once(db):
    """Mirrors the production worker session boundary:

    Session A: claim_next_production_transaction_action() → commit → close
    Session B: second claimant proves the same action is unavailable
    Session C: execute_transaction_decision_action() on the claimed action
    Session D: fresh verification of approved/finalized state
    """
    package = _package(db, suffix="concurrent-exec")
    transaction, action = _approval(db, code="B11C-CONC-EXEC", package=package)
    db.commit()

    # Session A: claim and commit (production claim boundary).
    session_claim = SessionLocal()
    claimed = tx_service.claim_next_production_transaction_action(
        session_claim, worker_name="b11c-worker-a"
    )
    assert claimed is not None
    assert claimed.id == action.id
    action_id = int(claimed.id)
    session_claim.commit()
    session_claim.close()

    # Session B: concurrent claimant — action already claimed, not eligible.
    session_second = SessionLocal()
    second = tx_service.claim_next_production_transaction_action(
        session_second, worker_name="b11c-worker-b"
    )
    assert second is None
    session_second.rollback()
    session_second.close()

    # Session C: fresh execution session executes the claimed action.
    session_exec = SessionLocal()
    client = _fake_client()
    try:
        result = tx_service.execute_transaction_decision_action(
            session_exec,
            action_id=action_id,
            worker_name="b11c-worker-a",
            client=client,
        )
        session_exec.commit()
        assert result["transaction_status"] == "approved"
        assert client.send_message.call_count == 1
    finally:
        session_exec.rollback()
        session_exec.close()

    # Session D: fresh verification session — no stale identity map.
    session_verify = SessionLocal()
    try:
        assert (
            session_verify.get(PaymentTransaction, transaction.id).status
            == "approved"
        )
        assert session_verify.get(TelegramAction, action_id).status == "completed"
        entitlements = list(
            session_verify.scalars(
                select(VipEntitlement).where(
                    VipEntitlement.user_id == USER_ID,
                    VipEntitlement.package_id == package.id,
                )
            ).all()
        )
        assert len(entitlements) == 1
        assert entitlements[0].status == "active"
    finally:
        session_verify.rollback()
        session_verify.close()