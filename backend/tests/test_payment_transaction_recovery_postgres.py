"""Real PostgreSQL safety tests for payment transaction recovery.

This module is intentionally opt-in. Normal test runs skip it unless
B03E_POSTGRES_TEST=1 is explicitly set.

When explicitly enabled, collection fails closed unless the runtime is the
dedicated local disposable B03E PostgreSQL environment with every Telegram
execution gate disabled.
"""

import os

import pytest
from sqlalchemy.engine import make_url


B03E_MARKER = os.getenv("B03E_POSTGRES_TEST")

if B03E_MARKER != "1":
    pytest.skip(
        "B03E PostgreSQL tests require B03E_POSTGRES_TEST=1",
        allow_module_level=True,
    )


_FALSE_VALUES = {"0", "false", "no", "off"}

_guard_errors: list[str] = []

if os.getenv("APP_ENV") != "test":
    _guard_errors.append("APP_ENV must be exactly 'test'.")

_database_url = os.getenv("DATABASE_URL", "")

try:
    _url = make_url(_database_url)
except Exception as exc:
    raise RuntimeError(
        "B03E safety guard rejected invalid DATABASE_URL."
    ) from exc

if not _url.drivername.startswith("postgresql"):
    _guard_errors.append(
        "DATABASE_URL dialect must be PostgreSQL."
    )

if _url.host not in {"localhost", "127.0.0.1"}:
    _guard_errors.append(
        "DATABASE_URL host must be localhost or 127.0.0.1."
    )

if _url.database != "viralinmas_b03e_test":
    _guard_errors.append(
        "DATABASE_URL database must be viralinmas_b03e_test."
    )

if _url.port != 55432:
    _guard_errors.append(
        "DATABASE_URL port must be exactly 55432."
    )

if _url.username != "viralinmas_b03e":
    _guard_errors.append(
        "DATABASE_URL username must be exactly viralinmas_b03e."
    )

_TELEGRAM_FALSE_FLAGS = (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
)

for _flag in _TELEGRAM_FALSE_FLAGS:
    _value = os.getenv(_flag)
    if (
        _value is None
        or _value.strip().lower() not in _FALSE_VALUES
    ):
        _guard_errors.append(
            f"{_flag} must be explicitly false."
        )

if _guard_errors:
    raise RuntimeError(
        "Unsafe B03E PostgreSQL test environment:\n- "
        + "\n- ".join(_guard_errors)
    )


# Import application modules only after the fail-closed guard passes.
from app.db.session import SessionLocal
from app.models import TelegramAction
from app.services import payment_transaction_worker_service as service


TEST_USER_ID = 123456


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


def _production_payload(
    *,
    manual_finalization: bool,
) -> dict:
    payload = {
        "contract_version": 2,
        "transaction_id": 9001,
        "transaction_code": "B03E-G1-001",
        "decision": "approve",
        "environment": "production",
        "execution_enabled": True,
        "worker_ready": True,
        "package_ids": [501],
    }

    if manual_finalization:
        payload.update(
            {
                "manual_finalization_pending": True,
                "delivery_checkpoint": {
                    "manual_recovery": True,
                    "message_id": 7001,
                    "chat_id": TEST_USER_ID,
                },
            }
        )

    return payload


def _add_action(
    db,
    *,
    attempt_count: int,
    manual_finalization: bool,
    idempotency_key: str,
) -> TelegramAction:
    action = TelegramAction(
        action_type="payment_transaction_approve",
        bot_key="payment",
        user_id=TEST_USER_ID,
        chat_id=TEST_USER_ID,
        status="planned",
        attempt_count=attempt_count,
        idempotency_key=idempotency_key,
        payload=_production_payload(
            manual_finalization=manual_finalization,
        ),
    )

    db.add(action)
    db.flush()

    return action


def test_pg_jsonb_claim_matches_nested_execution_contract(db):
    action = _add_action(
        db,
        attempt_count=service.MAX_TELEGRAM_ACTION_ATTEMPTS,
        manual_finalization=True,
        idempotency_key="b03e-g1-jsonb-positive",
    )

    claimed = service.claim_next_production_transaction_action(
        db,
        worker_name="b03e-gate1",
    )

    assert claimed is not None
    assert claimed.id == action.id

    db.expire_all()

    persisted = db.get(TelegramAction, action.id)

    assert persisted is not None
    assert persisted.status == "processing"
    assert (
        persisted.attempt_count
        == service.MAX_TELEGRAM_ACTION_ATTEMPTS
    )
    assert persisted.locked_by == "b03e-gate1"

    assert (
        "manual_finalization_pending"
        not in persisted.payload
    )

    checkpoint = persisted.payload["delivery_checkpoint"]

    assert checkpoint["manual_recovery"] is True
    assert checkpoint["message_id"] == 7001
    assert checkpoint["chat_id"] == TEST_USER_ID


def test_pg_retry_cap_without_manual_permission_is_not_claimed(db):
    action = _add_action(
        db,
        attempt_count=service.MAX_TELEGRAM_ACTION_ATTEMPTS,
        manual_finalization=False,
        idempotency_key="b03e-g1-retry-cap-negative",
    )

    claimed = service.claim_next_production_transaction_action(
        db,
        worker_name="b03e-gate1",
    )

    assert claimed is None

    db.expire_all()

    persisted = db.get(TelegramAction, action.id)

    assert persisted is not None
    assert persisted.status == "planned"
    assert (
        persisted.attempt_count
        == service.MAX_TELEGRAM_ACTION_ATTEMPTS
    )
    assert persisted.locked_by is None


def _cleanup_committed_actions(*idempotency_keys: str) -> None:
    """Remove only fixtures committed by PostgreSQL locking tests."""
    cleanup = SessionLocal()
    try:
        (
            cleanup.query(TelegramAction)
            .filter(
                TelegramAction.idempotency_key.in_(
                    idempotency_keys
                )
            )
            .delete(
                synchronize_session=False
            )
        )
        cleanup.commit()
    finally:
        cleanup.close()


def test_pg_skip_locked_claims_different_rows_between_open_transactions():
    key_a = "b03e-g2-two-rows-a"
    key_b = "b03e-g2-two-rows-b"

    seed = SessionLocal()

    try:
        action_a = _add_action(
            seed,
            attempt_count=0,
            manual_finalization=False,
            idempotency_key=key_a,
        )

        action_b = _add_action(
            seed,
            attempt_count=0,
            manual_finalization=False,
            idempotency_key=key_b,
        )

        first_id = action_a.id
        second_id = action_b.id

        seed.commit()

    finally:
        seed.close()

    session_a = SessionLocal()
    session_b = SessionLocal()

    try:
        claimed_a = (
            service.claim_next_production_transaction_action(
                session_a,
                worker_name="b03e-gate2-a",
            )
        )

        assert claimed_a is not None
        assert claimed_a.id == first_id

        # IMPORTANT:
        # Session A remains uncommitted here, so first row
        # stays locked by PostgreSQL.
        claimed_b = (
            service.claim_next_production_transaction_action(
                session_b,
                worker_name="b03e-gate2-b",
            )
        )

        assert claimed_b is not None
        assert claimed_b.id == second_id
        assert claimed_b.id != claimed_a.id

    finally:
        session_b.rollback()
        session_b.close()

        session_a.rollback()
        session_a.close()

        _cleanup_committed_actions(
            key_a,
            key_b,
        )


def test_pg_skip_locked_single_row_is_not_double_claimed():
    key = "b03e-g2-single-row"

    seed = SessionLocal()

    try:
        action = _add_action(
            seed,
            attempt_count=0,
            manual_finalization=False,
            idempotency_key=key,
        )

        action_id = action.id

        seed.commit()

    finally:
        seed.close()

    session_a = SessionLocal()
    session_b = SessionLocal()

    try:
        claimed_a = (
            service.claim_next_production_transaction_action(
                session_a,
                worker_name="b03e-gate2-single-a",
            )
        )

        assert claimed_a is not None
        assert claimed_a.id == action_id

        # Row is still locked because Session A has not committed.
        claimed_b = (
            service.claim_next_production_transaction_action(
                session_b,
                worker_name="b03e-gate2-single-b",
            )
        )

        assert claimed_b is None

    finally:
        session_b.rollback()
        session_b.close()

        session_a.rollback()
        session_a.close()

        _cleanup_committed_actions(key)


# ============================================================
# B03E-1C — retry-cap finalization + crash semantics
# ============================================================

from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

from sqlalchemy import select

from app.models import (
    AuditLog,
    PaymentTransaction,
    TransactionItem,
    VipPackage,
)
from app.services import telegram_worker_service as generic_worker


GATE3_USER_ID = 323456
GATE3_TRANSACTION_CODE = "B03E-G3-001"
GATE3_ACTION_KEY = "b03e-g3-manual-finalization"
GATE3_PACKAGE_NAME = "B03E Gate 3 Package"


def _cleanup_gate3_fixture() -> None:
    cleanup = SessionLocal()

    try:
        transaction_ids = list(
            cleanup.scalars(
                select(PaymentTransaction.id).where(
                    PaymentTransaction.transaction_code
                    == GATE3_TRANSACTION_CODE
                )
            ).all()
        )

        package_ids = list(
            cleanup.scalars(
                select(TransactionItem.package_id).where(
                    TransactionItem.transaction_code
                    == GATE3_TRANSACTION_CODE
                )
            ).all()
        )

        cleanup.query(TelegramAction).filter(
            TelegramAction.idempotency_key
            == GATE3_ACTION_KEY
        ).delete(
            synchronize_session=False
        )

        if transaction_ids:
            cleanup.query(AuditLog).filter(
                AuditLog.resource_type
                == "payment_transaction",
                AuditLog.resource_id.in_(
                    [str(value) for value in transaction_ids]
                ),
            ).delete(
                synchronize_session=False
            )

        cleanup.query(TransactionItem).filter(
            TransactionItem.transaction_code
            == GATE3_TRANSACTION_CODE
        ).delete(
            synchronize_session=False
        )

        cleanup.query(PaymentTransaction).filter(
            PaymentTransaction.transaction_code
            == GATE3_TRANSACTION_CODE
        ).delete(
            synchronize_session=False
        )

        if package_ids:
            cleanup.query(VipPackage).filter(
                VipPackage.id.in_(package_ids)
            ).delete(
                synchronize_session=False
            )

        cleanup.commit()

    finally:
        cleanup.close()


def _seed_gate3_ambiguous_recovery_fixture():
    _cleanup_gate3_fixture()

    seed = SessionLocal()

    try:
        package = VipPackage(
            nama=GATE3_PACKAGE_NAME,
            harga=10000,
            duration_days=30,
            link="https://example.invalid/b03e-gate3",
            is_visible=1,
        )

        seed.add(package)
        seed.flush()

        tx = PaymentTransaction(
            user_id=GATE3_USER_ID,
            package_type="single",
            package_label=GATE3_PACKAGE_NAME,
            harga_bayar=10000,
            status="processing",
            transaction_code=GATE3_TRANSACTION_CODE,
            source="self_service",
        )

        seed.add(tx)
        seed.flush()

        item = TransactionItem(
            transaction_code=GATE3_TRANSACTION_CODE,
            package_id=package.id,
            package_name_snapshot=GATE3_PACKAGE_NAME,
            package_price_snapshot=10000,
        )

        seed.add(item)

        action = TelegramAction(
            action_type="payment_transaction_approve",
            bot_key="payment",
            user_id=GATE3_USER_ID,
            chat_id=GATE3_USER_ID,
            status="failed",
            attempt_count=service.MAX_TELEGRAM_ACTION_ATTEMPTS,
            idempotency_key=GATE3_ACTION_KEY,
            created_by=None,
            result={
                "ambiguous_delivery": True,
            },
            payload={
                "contract_version": 2,
                "transaction_id": tx.id,
                "transaction_code": GATE3_TRANSACTION_CODE,
                "decision": "approve",
                "environment": "production",
                "execution_enabled": True,
                "worker_ready": True,
                "package_ids": [package.id],
                "delivery_started_at": (
                    "2026-09-10T10:00:00+00:00"
                ),
            },
        )

        seed.add(action)
        seed.flush()

        action_id = action.id
        transaction_id = tx.id

        seed.commit()

        return action_id, transaction_id

    finally:
        seed.close()


def _seed_manual_finalization_action(
    idempotency_key: str,
) -> int:
    _cleanup_committed_actions(idempotency_key)

    seed = SessionLocal()

    try:
        action = _add_action(
            seed,
            attempt_count=service.MAX_TELEGRAM_ACTION_ATTEMPTS,
            manual_finalization=True,
            idempotency_key=idempotency_key,
        )

        action_id = action.id

        seed.commit()

        return action_id

    finally:
        seed.close()


def test_pg_manual_finalization_at_retry_cap_preserves_attempt_count():
    action_id, transaction_id = (
        _seed_gate3_ambiguous_recovery_fixture()
    )

    recovery_db = SessionLocal()

    try:
        service.recover_ambiguous_transaction_action(
            recovery_db,
            action_id=action_id,
            recovered_by=999,
            resolution="DELIVERED",
            reason="B03E verified Telegram delivery",
            telegram_message_id=8001,
            telegram_chat_id=GATE3_USER_ID,
        )

        recovery_db.commit()

    finally:
        recovery_db.close()

    claim_db = SessionLocal()

    try:
        claimed = (
            service.claim_next_production_transaction_action(
                claim_db,
                worker_name="b03e-gate3",
            )
        )

        assert claimed is not None
        assert claimed.id == action_id

        assert (
            claimed.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        assert (
            "manual_finalization_pending"
            not in claimed.payload
        )

        assert (
            claimed.payload[
                "delivery_checkpoint"
            ]["manual_recovery"]
            is True
        )

        # Mirror production worker boundary:
        # claim is durable before execution/finalization.
        claim_db.commit()

    finally:
        claim_db.close()

    client = Mock()

    execute_db = SessionLocal()

    try:
        with (
            patch.object(
                service,
                "consume_transaction_promo",
                return_value=False,
            ),
            patch.object(
                service,
                "grant_transaction_entitlements",
                return_value=[],
            ),
        ):
            service.execute_approval_action(
                execute_db,
                action_id=action_id,
                worker_name="b03e-gate3",
                client=client,
            )

    finally:
        execute_db.close()

    assert client.mock_calls == []

    verify = SessionLocal()

    try:
        action = verify.get(
            TelegramAction,
            action_id,
        )

        tx = verify.get(
            PaymentTransaction,
            transaction_id,
        )

        assert action is not None
        assert tx is not None

        assert action.status == "completed"
        assert tx.status == "approved"

        assert (
            action.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        assert (
            "manual_finalization_pending"
            not in action.payload
        )

        assert (
            action.payload[
                "delivery_checkpoint"
            ]["manual_recovery"]
            is True
        )

    finally:
        verify.close()

        _cleanup_gate3_fixture()


def test_pg_manual_finalization_claim_rollback_restores_permission():
    key = "b03e-g4a-rollback"

    action_id = _seed_manual_finalization_action(
        key
    )

    session_a = SessionLocal()

    try:
        claimed = (
            service.claim_next_production_transaction_action(
                session_a,
                worker_name="b03e-g4a-a",
            )
        )

        assert claimed is not None
        assert claimed.id == action_id

        assert (
            "manual_finalization_pending"
            not in claimed.payload
        )

        # Crash BEFORE production claim commit.
        session_a.rollback()

    finally:
        session_a.close()

    verify = SessionLocal()

    try:
        restored = verify.get(
            TelegramAction,
            action_id,
        )

        assert restored is not None
        assert restored.status == "planned"

        assert (
            restored.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        assert (
            restored.payload[
                "manual_finalization_pending"
            ]
            is True
        )

        assert (
            restored.payload[
                "delivery_checkpoint"
            ]["manual_recovery"]
            is True
        )

    finally:
        verify.close()

    session_b = SessionLocal()

    try:
        reclaimed = (
            service.claim_next_production_transaction_action(
                session_b,
                worker_name="b03e-g4a-b",
            )
        )

        assert reclaimed is not None
        assert reclaimed.id == action_id

        assert (
            reclaimed.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        session_b.rollback()

    finally:
        session_b.close()

        _cleanup_committed_actions(key)


def test_pg_manual_finalization_claim_commit_crash_never_reclaims():
    key = "b03e-g4b-committed-crash"

    action_id = _seed_manual_finalization_action(
        key
    )

    session_a = SessionLocal()

    try:
        claimed = (
            service.claim_next_production_transaction_action(
                session_a,
                worker_name="b03e-g4b-crashed-worker",
            )
        )

        assert claimed is not None
        assert claimed.id == action_id

        assert (
            claimed.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        # Production worker commits here.
        session_a.commit()

        # Simulated process crash:
        # do NOT execute transaction decision/finalizer.

    finally:
        session_a.close()

    verify = SessionLocal()

    try:
        crashed = verify.get(
            TelegramAction,
            action_id,
        )

        assert crashed is not None
        assert crashed.status == "processing"

        assert (
            crashed.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        assert (
            "manual_finalization_pending"
            not in crashed.payload
        )

        assert (
            crashed.payload[
                "delivery_checkpoint"
            ]["manual_recovery"]
            is True
        )

        assert (
            crashed.locked_by
            == "b03e-g4b-crashed-worker"
        )

    finally:
        verify.close()

    next_worker = SessionLocal()

    try:
        reclaimed = (
            service.claim_next_production_transaction_action(
                next_worker,
                worker_name="b03e-g4b-next-worker",
            )
        )

        assert reclaimed is None

        next_worker.rollback()

    finally:
        next_worker.close()

        _cleanup_committed_actions(key)


def test_pg_stale_recovery_after_committed_finalization_is_fail_safe():
    key = "b03e-g4c-stale"

    action_id = _seed_manual_finalization_action(
        key
    )

    claim_db = SessionLocal()

    try:
        claimed = (
            service.claim_next_production_transaction_action(
                claim_db,
                worker_name="b03e-g4c-crashed-worker",
            )
        )

        assert claimed is not None
        assert claimed.id == action_id

        claim_db.commit()

    finally:
        claim_db.close()

    make_stale = SessionLocal()

    try:
        action = make_stale.get(
            TelegramAction,
            action_id,
        )

        assert action is not None

        action.locked_at = (
            datetime.now(timezone.utc)
            - timedelta(minutes=10)
        )

        make_stale.commit()

    finally:
        make_stale.close()

    stale_db = SessionLocal()

    try:
        recovered = (
            generic_worker.recover_stale_processing_actions(
                stale_db,
                worker_name="b03e-g4c-stale-recovery",
                stale_after_seconds=120,
                bot_key="payment",
                action_type="payment_transaction_approve",
            )
        )

        assert [
            value.id
            for value in recovered
        ] == [action_id]

        stale_db.commit()

    finally:
        stale_db.close()

    verify = SessionLocal()

    try:
        action = verify.get(
            TelegramAction,
            action_id,
        )

        assert action is not None

        assert action.status == "failed"

        assert (
            action.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        assert (
            "manual_finalization_pending"
            not in action.payload
        )

        assert (
            action.payload[
                "delivery_checkpoint"
            ]["manual_recovery"]
            is True
        )

        assert action.result is not None
        assert action.result["stale_recovery"] is True
        assert action.result["retry_limit_reached"] is True
        assert action.result["telegram_api_called"] is False

    finally:
        verify.close()

    retry_db = SessionLocal()

    try:
        with pytest.raises(
            generic_worker.InvalidTelegramActionTransitionError
        ):
            generic_worker.retry_failed_action(
                retry_db,
                action_id=action_id,
                retried_by=999,
                reason="B03E stale diagnostic",
            )

        retry_db.rollback()

    finally:
        retry_db.close()

    claim_again = SessionLocal()

    try:
        claimed_again = (
            service.claim_next_production_transaction_action(
                claim_again,
                worker_name="b03e-g4c-next-worker",
            )
        )

        assert claimed_again is None

        claim_again.rollback()

    finally:
        claim_again.close()

        _cleanup_committed_actions(key)


def test_pg_stale_manual_finalization_at_cap_is_reclaimed_without_resend():
    action_id, transaction_id = (
        _seed_gate3_ambiguous_recovery_fixture()
    )

    recovery_db = SessionLocal()

    try:
        service.recover_ambiguous_transaction_action(
            recovery_db,
            action_id=action_id,
            recovered_by=999,
            resolution="DELIVERED",
            reason="B03E verified Telegram delivery",
            telegram_message_id=9001,
            telegram_chat_id=GATE3_USER_ID,
        )

        recovery_db.commit()

    finally:
        recovery_db.close()

    first_claim = SessionLocal()

    try:
        claimed = (
            service.claim_next_production_transaction_action(
                first_claim,
                worker_name="b03e-g4d-crashed-worker",
            )
        )

        assert claimed is not None
        assert claimed.id == action_id

        assert (
            claimed.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        first_claim.commit()

    finally:
        first_claim.close()

    make_stale = SessionLocal()

    try:
        action = make_stale.get(
            TelegramAction,
            action_id,
        )

        assert action is not None

        action.locked_at = (
            datetime.now(timezone.utc)
            - timedelta(minutes=10)
        )

        make_stale.commit()

    finally:
        make_stale.close()

    reclaim_db = SessionLocal()

    try:
        reclaimed = (
            service.claim_next_production_transaction_action(
                reclaim_db,
                worker_name="b03e-g4d-reclaimer",
            )
        )

        assert reclaimed is not None
        assert reclaimed.id == action_id

        assert reclaimed.status == "processing"

        assert (
            reclaimed.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

        assert (
            "manual_finalization_pending"
            not in reclaimed.payload
        )

        assert (
            reclaimed.payload[
                "delivery_checkpoint"
            ]["manual_recovery"]
            is True
        )

        assert (
            reclaimed.locked_by
            == "b03e-g4d-reclaimer"
        )

        reclaim_db.commit()

    finally:
        reclaim_db.close()

    client = Mock()

    execute_db = SessionLocal()

    try:
        with (
            patch.object(
                service,
                "consume_transaction_promo",
                return_value=False,
            ),
            patch.object(
                service,
                "grant_transaction_entitlements",
                return_value=[],
            ),
        ):
            service.execute_approval_action(
                execute_db,
                action_id=action_id,
                worker_name="b03e-g4d-reclaimer",
                client=client,
            )

    finally:
        execute_db.close()

    assert client.mock_calls == []

    verify = SessionLocal()

    try:
        action = verify.get(
            TelegramAction,
            action_id,
        )

        tx = verify.get(
            PaymentTransaction,
            transaction_id,
        )

        assert action is not None
        assert tx is not None

        assert action.status == "completed"
        assert tx.status == "approved"

        assert (
            action.attempt_count
            == service.MAX_TELEGRAM_ACTION_ATTEMPTS
        )

    finally:
        verify.close()

        _cleanup_gate3_fixture()
