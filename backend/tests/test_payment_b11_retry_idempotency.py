"""B11 payment retry/idempotency PostgreSQL integration tests."""

import os
from datetime import datetime, timedelta, timezone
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
    PersonalInviteLink,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.services import payment_transaction_worker_service as tx_service
from app.services.telegram_worker_service import (
    InvalidTelegramActionTransitionError,
    fail_processing_action,
    retry_failed_action,
)


PREFIX = "b11-"
USER_ID = 9110001
GROUP_ID = -100911


def _fake_client(*, invite_error: Exception | None = None, send_error: Exception | None = None):
    client = MagicMock()
    if invite_error is not None:
        client.create_chat_invite_link.side_effect = invite_error
    else:
        client.create_chat_invite_link.return_value = {
            "invite_link": "https://t.me/+b11-personal"
        }
    if send_error is not None:
        client.send_message.side_effect = send_error
    else:
        client.send_message.return_value = {
            "message_id": 911001,
            "chat": {"id": USER_ID},
        }
    return client


def _package(db, *, suffix: str, static_link: str | None = "https://t.me/+b11-static"):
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


def _approval(db, *, code: str, package: VipPackage):
    transaction = PaymentTransaction(
        user_id=USER_ID,
        package_type="single",
        package_label="B11 Test",
        harga_bayar=50000,
        promo_used=None,
        status="pending",
        transaction_code=code,
        source="self_service",
        created_by=None,
    )
    db.add(transaction)
    db.flush()
    db.add(
        TransactionItem(
            transaction_code=code,
            package_id=package.id,
            package_name_snapshot=package.nama or "B11",
            package_price_snapshot=package.harga,
        )
    )
    db.flush()
    action = TelegramAction(
        action_type="payment_transaction_approve",
        bot_key="payment",
        user_id=USER_ID,
        chat_id=USER_ID,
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


def _rejection(db, *, code: str, package: VipPackage):
    transaction, action = _approval(db, code=code, package=package)
    action.action_type = "payment_transaction_reject"
    action.idempotency_key = f"{PREFIX}reject-{code}"
    action.payload = {**action.payload, "decision": "reject", "reason": "B11 reject"}
    return transaction, action


def _cleanup(db):
    transaction_ids = list(
        db.scalars(
            select(PaymentTransaction.id).where(
                PaymentTransaction.transaction_code.like("B11-%")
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
        delete(PersonalInviteLink).where(PersonalInviteLink.user_id == USER_ID)
    )
    db.execute(
        delete(VipEntitlement).where(VipEntitlement.user_id == USER_ID)
    )
    db.execute(
        delete(TelegramAction).where(TelegramAction.idempotency_key.like(PREFIX + "%"))
    )
    db.execute(
        delete(TransactionItem).where(TransactionItem.transaction_code.like("B11-%"))
    )
    db.execute(
        delete(PaymentTransaction).where(
            PaymentTransaction.transaction_code.like("B11-%")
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


def _claim(db, *, worker_name: str):
    action = tx_service.claim_next_production_transaction_action(
        db, worker_name=worker_name
    )
    assert action is not None
    action_id = int(action.id)
    db.commit()
    return action_id


def test_b11_pg_safe_retry_success_exactly_once(db):
    package = _package(db, suffix="safe-retry", static_link=None)
    transaction, action = _approval(
        db, code="B11-SAFE-RETRY", package=package
    )
    db.commit()

    action_id = _claim(db, worker_name="b11-safe-first")
    first_client = _fake_client(invite_error=RuntimeError("pre-delivery transient"))

    with pytest.raises(RuntimeError, match="pre-delivery transient"):
        tx_service.execute_transaction_decision_action(
            db,
            action_id=action_id,
            worker_name="b11-safe-first",
            client=first_client,
        )

    failed_action = db.get(TelegramAction, action_id)
    failed_transaction = db.get(PaymentTransaction, transaction.id)
    failed_payload = dict(failed_action.payload or {})
    assert failed_action.status == "processing"
    assert failed_transaction.status == "pending"
    assert "delivery_started_at" not in failed_payload
    assert "delivery_checkpoint" not in failed_payload
    assert first_client.send_message.call_count == 0

    fail_processing_action(
        db,
        action_id=action_id,
        worker_name="b11-safe-first",
        error_message="pre-delivery transient",
        result={
            "success": False,
            "ambiguous_delivery": False,
            "telegram_api_called": False,
        },
    )
    db.commit()

    retry_failed_action(
        db,
        action_id=action_id,
        retried_by=1,
        reason="retry deterministic pre-delivery failure",
    )
    db.commit()

    assert _claim(db, worker_name="b11-safe-second") == action_id
    second_client = _fake_client()
    result = tx_service.execute_transaction_decision_action(
        db,
        action_id=action_id,
        worker_name="b11-safe-second",
        client=second_client,
    )

    assert result["transaction_status"] == "approved"
    assert result["promo_consumed"] is False
    assert db.get(PaymentTransaction, transaction.id).status == "approved"
    entitlements = list(
        db.scalars(
            select(VipEntitlement).where(
                VipEntitlement.user_id == USER_ID,
                VipEntitlement.package_id == package.id,
            )
        ).all()
    )
    assert len(entitlements) == 1
    assert db.get(TelegramAction, action_id).status == "completed"
    assert first_client.send_message.call_count + second_client.send_message.call_count == 1
    audits = list(
        db.scalars(
            select(AuditLog).where(
                AuditLog.action == "payment.transaction.approve.finalize",
                AuditLog.resource_id == str(transaction.id),
            )
        ).all()
    )
    assert len(audits) == 1

    reentry_client = _fake_client()
    with pytest.raises(tx_service.PaymentTransactionWorkerError):
        tx_service.execute_transaction_decision_action(
            db,
            action_id=action_id,
            worker_name="b11-safe-reentry",
            client=reentry_client,
        )
    assert reentry_client.send_message.call_count == 0
    assert db.scalar(
        select(VipEntitlement).where(
            VipEntitlement.user_id == USER_ID,
            VipEntitlement.package_id == package.id,
        )
    ) is not None


def test_b11_pg_ambiguous_delivery_blocks_generic_retry(db):
    package = _package(db, suffix="ambiguous")
    transaction, action = _approval(db, code="B11-AMBIGUOUS", package=package)
    db.commit()

    action_id = _claim(db, worker_name="b11-ambiguous")
    first_client = _fake_client(send_error=RuntimeError("unknown delivery result"))

    with pytest.raises(tx_service.PaymentTransactionAmbiguousDeliveryError):
        tx_service.execute_transaction_decision_action(
            db,
            action_id=action_id,
            worker_name="b11-ambiguous",
            client=first_client,
        )

    ambiguous_action = db.get(TelegramAction, action_id)
    ambiguous_payload = dict(ambiguous_action.payload or {})
    assert ambiguous_action.status == "processing"
    assert db.get(PaymentTransaction, transaction.id).status == "processing"
    assert ambiguous_payload.get("delivery_started_at")
    assert "delivery_checkpoint" not in ambiguous_payload
    assert first_client.send_message.call_count == 1

    fail_processing_action(
        db,
        action_id=action_id,
        worker_name="b11-ambiguous",
        error_message="unknown delivery result",
        result={
            "success": False,
            "ambiguous_delivery": True,
            "manual_recovery_required": True,
            "telegram_api_called": True,
        },
    )
    db.commit()

    with pytest.raises(
        InvalidTelegramActionTransitionError,
        match="Generic retry diblokir",
    ):
        retry_failed_action(
            db,
            action_id=action_id,
            retried_by=1,
            reason="unsafe generic retry must fail",
        )

    assert first_client.send_message.call_count == 1
    assert db.scalar(
        select(VipEntitlement).where(
            VipEntitlement.user_id == USER_ID,
            VipEntitlement.package_id == package.id,
        )
    ) is None


def test_b11_pg_ambiguous_not_delivered_recovery_retries_safely(db):
    package = _package(db, suffix="manual-recovery")
    transaction, action = _approval(
        db, code="B11-MANUAL-RECOVERY", package=package
    )
    db.commit()

    action_id = _claim(db, worker_name="b11-manual-first")
    first_client = _fake_client(send_error=RuntimeError("unknown delivery result"))
    with pytest.raises(tx_service.PaymentTransactionAmbiguousDeliveryError):
        tx_service.execute_transaction_decision_action(
            db,
            action_id=action_id,
            worker_name="b11-manual-first",
            client=first_client,
        )

    fail_processing_action(
        db,
        action_id=action_id,
        worker_name="b11-manual-first",
        error_message="unknown delivery result",
        result={"success": False, "ambiguous_delivery": True},
    )
    db.commit()

    tx_service.recover_ambiguous_transaction_action(
        db,
        action_id=action_id,
        recovered_by=1,
        resolution="NOT_DELIVERED",
        reason="owner verified no delivery",
    )
    db.commit()

    recovered = db.get(TelegramAction, action_id)
    recovered_payload = dict(recovered.payload or {})
    assert recovered.status == "planned"
    assert db.get(PaymentTransaction, transaction.id).status == "pending"
    assert "delivery_started_at" not in recovered_payload
    assert "delivery_checkpoint" not in recovered_payload

    assert _claim(db, worker_name="b11-manual-second") == action_id
    second_client = _fake_client()
    result = tx_service.execute_transaction_decision_action(
        db,
        action_id=action_id,
        worker_name="b11-manual-second",
        client=second_client,
    )
    assert result["transaction_status"] == "approved"
    assert first_client.send_message.call_count == 1
    assert second_client.send_message.call_count == 1
    assert len(
        list(
            db.scalars(
                select(VipEntitlement).where(
                    VipEntitlement.user_id == USER_ID,
                    VipEntitlement.package_id == package.id,
                )
            ).all()
        )
    ) == 1


def test_b11_pg_reject_full_path_and_reentry(db):
    package = _package(db, suffix="reject")
    transaction, action = _rejection(db, code="B11-REJECT", package=package)
    db.commit()

    action_id = _claim(db, worker_name="b11-reject")
    client = _fake_client()
    result = tx_service.execute_transaction_decision_action(
        db,
        action_id=action_id,
        worker_name="b11-reject",
        client=client,
    )

    assert result["transaction_status"] == "rejected"
    assert result["promo_released"] is False
    assert db.get(PaymentTransaction, transaction.id).status == "rejected"
    assert db.get(TelegramAction, action_id).status == "completed"
    assert client.send_message.call_count == 1
    assert db.scalar(
        select(VipEntitlement).where(
            VipEntitlement.user_id == USER_ID,
            VipEntitlement.package_id == package.id,
        )
    ) is None
    audits = list(
        db.scalars(
            select(AuditLog).where(
                AuditLog.action == "payment.transaction.reject.finalize",
                AuditLog.resource_id == str(transaction.id),
            )
        ).all()
    )
    assert len(audits) == 1

    second_client = _fake_client()
    with pytest.raises(tx_service.PaymentTransactionWorkerError):
        tx_service.execute_transaction_decision_action(
            db,
            action_id=action_id,
            worker_name="b11-reject-reentry",
            client=second_client,
        )
    assert second_client.send_message.call_count == 0


@pytest.mark.parametrize(
    ("next_attempt_at", "claimable"),
    [
        (datetime.now(timezone.utc) + timedelta(hours=1), False),
        (datetime.now(timezone.utc) - timedelta(seconds=1), True),
        (None, True),
    ],
)
def test_b11_pg_next_attempt_at_claim_query(db, next_attempt_at, claimable):
    suffix = "due" if claimable else "future"
    package = _package(db, suffix=f"schedule-{suffix}")
    _, action = _approval(db, code=f"B11-SCHEDULE-{suffix}", package=package)
    action.next_attempt_at = next_attempt_at
    db.commit()

    claimed = tx_service.claim_next_production_transaction_action(
        db, worker_name=f"b11-schedule-{suffix}"
    )
    if claimable:
        assert claimed is not None
        assert claimed.id == action.id
    else:
        assert claimed is None
        assert db.get(TelegramAction, action.id).status == "planned"
