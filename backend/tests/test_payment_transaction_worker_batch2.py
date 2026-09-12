from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.models import PaymentTransaction, Promo, PromoReservation, TelegramAction, VipPackage
from app.services.payment_entitlement_grant_service import compute_extended_expiry
from app.services.payment_personal_invite_service import (
    PaymentPersonalInviteError,
    validate_existing_personal_invite,
)
from app.services.payment_promo_finalization_service import (
    consume_transaction_promo,
    release_transaction_promo,
)
from app.services.payment_transaction_worker_service import (
    PaymentTransactionAmbiguousDeliveryError,
    PaymentTransactionWorkerSafetyError,
    _approval_access_message,
    validate_transaction_action,
)


def transaction_action(**overrides):
    payload = {
        "contract_version": 2,
        "transaction_id": 10,
        "transaction_code": "TRX-10",
        "decision": "approve",
        "environment": "production",
        "execution_enabled": True,
        "worker_ready": True,
    }
    payload.update(overrides.pop("payload", {}))
    values = {
        "id": 9,
        "bot_key": "payment",
        "action_type": "payment_transaction_approve",
        "payload": payload,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_validate_transaction_action_requires_v2_explicit_gates():
    assert validate_transaction_action(transaction_action()) == "approve"

    with pytest.raises(PaymentTransactionWorkerSafetyError):
        validate_transaction_action(
            transaction_action(payload={"execution_enabled": False})
        )

    with pytest.raises(PaymentTransactionWorkerSafetyError):
        validate_transaction_action(
            transaction_action(payload={"contract_version": 1})
        )


def test_validate_reject_action_matches_decision():
    action = transaction_action(
        action_type="payment_transaction_reject",
        payload={"decision": "reject"},
    )
    assert validate_transaction_action(action) == "reject"


def test_entitlement_lifetime_and_extension_match_payment_bot_contract():
    now = datetime(2026, 9, 10, tzinfo=timezone.utc)
    assert compute_extended_expiry(
        existing_expires_at=now + timedelta(days=10),
        duration_days=None,
        reference_time=now,
    ) is None

    extended = compute_extended_expiry(
        existing_expires_at=now + timedelta(days=10),
        duration_days=30,
        reference_time=now,
    )
    assert extended == now + timedelta(days=40)

    restarted = compute_extended_expiry(
        existing_expires_at=now - timedelta(days=1),
        duration_days=30,
        reference_time=now,
    )
    assert restarted == now + timedelta(days=30)


def test_personal_invite_validation_blocks_retired_and_wrong_chat():
    record = SimpleNamespace(
        is_retired=False,
        chat_id=-100123,
        creates_join_request=True,
    )
    validate_existing_personal_invite(record, chat_id=-100123)

    retired = SimpleNamespace(
        is_retired=True,
        chat_id=-100123,
        creates_join_request=True,
    )
    with pytest.raises(PaymentPersonalInviteError):
        validate_existing_personal_invite(retired, chat_id=-100123)

    with pytest.raises(PaymentPersonalInviteError):
        validate_existing_personal_invite(record, chat_id=-100999)


def test_access_message_escapes_package_name_and_link():
    message = _approval_access_message(
        [("VIP <A>", "https://example.test/?x=<unsafe>")]
    )
    assert "VIP &lt;A&gt;" in message
    assert "&lt;unsafe&gt;" in message
    assert "PANDUAN AKSES GRUP VIP" in message


class ScalarDb:
    def __init__(self, values):
        self.values = list(values)
        self.flush_count = 0

    def scalar(self, _query):
        return self.values.pop(0) if self.values else None

    def flush(self):
        self.flush_count += 1


def test_consume_promo_reservation_is_idempotent():
    tx = PaymentTransaction(transaction_code="TRX-1", promo_used="PROMO")
    reservation = PromoReservation(
        transaction_code="TRX-1",
        promo_code="PROMO",
        status="reserved",
    )
    db = ScalarDb([reservation])
    assert consume_transaction_promo(db, transaction=tx) is True
    assert reservation.status == "consumed"
    assert db.flush_count == 1

    db = ScalarDb([reservation])
    assert consume_transaction_promo(db, transaction=tx) is False


def test_release_promo_decrements_once_and_supports_legacy_missing_reservation():
    tx = PaymentTransaction(transaction_code="TRX-2", promo_used="PROMO")
    reservation = PromoReservation(
        transaction_code="TRX-2",
        promo_code="PROMO",
        status="reserved",
    )
    promo = Promo(kode="PROMO", type="fixed", terpakai=2)
    db = ScalarDb([reservation, promo])
    assert release_transaction_promo(db, transaction=tx) is True
    assert reservation.status == "released"
    assert promo.terpakai == 1

    legacy_promo = Promo(kode="PROMO", type="fixed", terpakai=1)
    db = ScalarDb([None, legacy_promo])
    assert release_transaction_promo(db, transaction=tx) is True
    assert legacy_promo.terpakai == 0


class InviteDb:
    def __init__(self, scalar_values):
        self.scalar_values = list(scalar_values)
        self.added = []
        self.commits = 0
        self.rollbacks = 0

    def scalar(self, _query):
        return self.scalar_values.pop(0) if self.scalar_values else None

    def add(self, row):
        self.added.append(row)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, row):
        if getattr(row, "id", None) is None:
            row.id = 77


class InviteClient:
    def __init__(self):
        self.created = []
        self.revoked = []

    def create_chat_invite_link(self, **kwargs):
        self.created.append(kwargs)
        return {"invite_link": "https://t.me/+generated"}

    def revoke_chat_invite_link(self, **kwargs):
        self.revoked.append(kwargs)
        return {"invite_link": kwargs["invite_link"], "is_revoked": True}


def test_personal_invite_provision_creates_join_request_and_persists():
    from app.services.payment_personal_invite_service import provision_personal_invite

    db = InviteDb([None])
    client = InviteClient()
    package = VipPackage(id=5, nama="VIP", group_id=-100123, link=None)

    result = provision_personal_invite(
        db,
        client=client,
        user_id=123,
        package=package,
        created_by=9,
    )

    assert result.reused is False
    assert result.telegram_created is True
    assert result.record.invite_link == "https://t.me/+generated"
    assert result.record.creates_join_request is True
    assert result.record.source == "payment"
    assert client.created[0]["creates_join_request"] is True
    assert db.commits == 1


def test_personal_invite_provision_reuses_existing_without_telegram_call():
    from app.models import PersonalInviteLink
    from app.services.payment_personal_invite_service import provision_personal_invite

    existing = PersonalInviteLink(
        id=8,
        user_id=123,
        package_id=5,
        chat_id=-100123,
        invite_link="https://t.me/+existing",
        telegram_name="vm-u123-p5",
        creates_join_request=True,
        is_retired=False,
        source="payment",
    )
    db = InviteDb([existing])
    client = InviteClient()
    package = VipPackage(id=5, nama="VIP", group_id=-100123, link=None)

    result = provision_personal_invite(
        db,
        client=client,
        user_id=123,
        package=package,
        created_by=9,
    )

    assert result.reused is True
    assert result.telegram_created is False
    assert result.record is existing
    assert client.created == []


def test_approval_snapshot_blocks_changed_transaction_items():
    from app.services.payment_transaction_worker_service import (
        PaymentTransactionWorkerError,
        TransactionBundle,
        validate_approval_snapshot,
    )

    tx = SimpleNamespace(
        user_id=123,
        package_type="single",
        transaction_code="TRX-10",
    )
    bundle = TransactionBundle(
        transaction=tx,
        items=[SimpleNamespace(package_id=2)],
        packages=[],
    )
    action = transaction_action(
        user_id=123,
        payload={
            "transaction_code": "TRX-10",
            "package_ids": [1],
        },
    )
    with pytest.raises(PaymentTransactionWorkerError):
        validate_approval_snapshot(bundle, action)


def test_generic_retry_blocks_ambiguous_transaction_delivery():
    from app.services.telegram_worker_service import (
        InvalidTelegramActionTransitionError,
        ensure_failed_action_retry_is_safe,
    )

    ambiguous_result = SimpleNamespace(
        action_type="payment_transaction_approve",
        payload={},
        result={"ambiguous_delivery": True},
    )

    with pytest.raises(
        InvalidTelegramActionTransitionError,
        match="ambiguous Telegram delivery",
    ):
        ensure_failed_action_retry_is_safe(
            ambiguous_result
        )

    ambiguous_payload = SimpleNamespace(
        action_type="payment_transaction_reject",
        payload={
            "delivery_started_at": "2026-09-10T10:00:00+00:00",
        },
        result={},
    )

    with pytest.raises(
        InvalidTelegramActionTransitionError,
        match="ambiguous Telegram delivery",
    ):
        ensure_failed_action_retry_is_safe(
            ambiguous_payload
        )


def test_generic_retry_guard_allows_safe_failed_actions():
    from app.services.telegram_worker_service import (
        ensure_failed_action_retry_is_safe,
    )

    transaction_with_checkpoint = SimpleNamespace(
        action_type="payment_transaction_approve",
        payload={
            "delivery_started_at": "2026-09-10T10:00:00+00:00",
            "delivery_checkpoint": {
                "message_id": 123,
                "chat_id": 456,
            },
        },
        result={},
    )

    unrelated_action = SimpleNamespace(
        action_type="payment_broadcast_send",
        payload={
            "delivery_started_at": "ignored-for-unrelated-action",
        },
        result={"ambiguous_delivery": True},
    )

    ensure_failed_action_retry_is_safe(
        transaction_with_checkpoint
    )
    ensure_failed_action_retry_is_safe(
        unrelated_action
    )


def test_transaction_recovery_readiness_accepts_failed_ambiguous_action():
    from app.services.payment_transaction_worker_service import (
        build_transaction_recovery_readiness,
    )

    action = SimpleNamespace(
        id=99,
        action_type="payment_transaction_approve",
        status="failed",
        payload={
            "transaction_id": 10,
            "delivery_started_at": "2026-09-10T10:00:00+00:00",
        },
        result={
            "ambiguous_delivery": True,
        },
    )

    readiness = build_transaction_recovery_readiness(action)

    assert readiness.action_id == 99
    assert readiness.transaction_id == 10
    assert readiness.decision == "approve"
    assert readiness.ambiguous_delivery is True
    assert readiness.can_manual_recover is True
    assert readiness.blockers == []


def test_transaction_recovery_readiness_blocks_non_failed_action():
    from app.services.payment_transaction_worker_service import (
        build_transaction_recovery_readiness,
    )

    action = SimpleNamespace(
        id=100,
        action_type="payment_transaction_reject",
        status="processing",
        payload={
            "transaction_id": 11,
            "delivery_started_at": "2026-09-10T10:00:00+00:00",
        },
        result={},
    )

    readiness = build_transaction_recovery_readiness(action)

    assert readiness.decision == "reject"
    assert readiness.ambiguous_delivery is True
    assert readiness.can_manual_recover is False
    assert "Action harus berstatus failed." in readiness.blockers


def test_transaction_recovery_readiness_blocks_non_ambiguous_failure():
    from app.services.payment_transaction_worker_service import (
        build_transaction_recovery_readiness,
    )

    action = SimpleNamespace(
        id=101,
        action_type="payment_transaction_approve",
        status="failed",
        payload={
            "transaction_id": 12,
        },
        result={
            "success": False,
        },
    )

    readiness = build_transaction_recovery_readiness(action)

    assert readiness.ambiguous_delivery is False
    assert readiness.can_manual_recover is False
    assert (
        "Action tidak memiliki ambiguous Telegram delivery."
        in readiness.blockers
    )


def test_transaction_recovery_readiness_rejects_non_transaction_action():
    from app.services.payment_transaction_worker_service import (
        PaymentTransactionWorkerError,
        build_transaction_recovery_readiness,
    )

    action = SimpleNamespace(
        id=102,
        action_type="membership_revoke",
        status="failed",
        payload={
            "transaction_id": 12,
        },
        result={},
    )

    with pytest.raises(
        PaymentTransactionWorkerError,
        match="bukan transaction decision action",
    ):
        build_transaction_recovery_readiness(action)


def test_transaction_recovery_api_route_registered():
    from app.main import app

    paths = app.openapi()["paths"]
    recovery_path = (
        "/api/v1/telegram-actions/{action_id}/transaction-recovery"
    )

    assert recovery_path in paths, "Endpoint transaction recovery belum terdaftar."
    assert "post" in paths[recovery_path], "Endpoint recovery harus mendukung POST."

def recovery_action_for_test(*, attempt_count=1):
    return TelegramAction(
        id=99,
        bot_key="payment",
        action_type="payment_transaction_approve",
        user_id=123,
        status="failed",
        attempt_count=attempt_count,
        payload={
            "contract_version": 2,
            "transaction_id": 10,
            "transaction_code": "TRX-10",
            "decision": "approve",
            "environment": "production",
            "execution_enabled": True,
            "worker_ready": True,
            "delivery_started_at": "2026-09-10T10:00:00+00:00",
        },
        result={"ambiguous_delivery": True},
    )


def test_manual_recovery_delivered_records_checkpoint_and_history():
    from app.services.payment_transaction_worker_service import (
        recover_ambiguous_transaction_action,
    )

    action = recovery_action_for_test()
    db = ScalarDb([action, PaymentTransaction(id=10, user_id=123, transaction_code="TRX-10", status="processing")])

    recovered = recover_ambiguous_transaction_action(
        db,
        action_id=99,
        recovered_by=7,
        resolution="DELIVERED",
        reason="Pesan telah diverifikasi owner",
        telegram_message_id=456,
        telegram_chat_id=123,
    )

    assert recovered is action
    assert action.status == "planned"
    checkpoint = action.payload["delivery_checkpoint"]
    assert checkpoint["message_id"] == 456
    assert checkpoint["chat_id"] == 123
    assert checkpoint["manual_recovery"] is True
    history = action.payload["manual_recovery_history"]
    assert history[-1]["recovered_by"] == 7
    assert history[-1]["previous_result"]["ambiguous_delivery"] is True
    assert action.payload["manual_recovery_last"]["resolution"] == "DELIVERED"
    assert action.result is None


def test_manual_recovery_not_delivered_clears_delivery_markers():
    from app.services.payment_transaction_worker_service import (
        recover_ambiguous_transaction_action,
    )

    action = recovery_action_for_test()
    db = ScalarDb([action, PaymentTransaction(id=10, user_id=123, transaction_code="TRX-10", status="processing")])

    recover_ambiguous_transaction_action(
        db,
        action_id=99,
        recovered_by=7,
        resolution="NOT_DELIVERED",
        reason="Owner memastikan pesan tidak terkirim",
    )

    assert action.status == "planned"
    assert "delivery_started_at" not in action.payload
    assert "delivery_checkpoint" not in action.payload
    assert action.attempt_count == 1
    assert action.payload["manual_recovery_last"]["resolution"] == "NOT_DELIVERED"


def test_manual_recovery_delivered_requires_message_identity():
    from app.services.payment_transaction_worker_service import (
        PaymentTransactionWorkerError,
        recover_ambiguous_transaction_action,
    )

    for identity in ({}, {"telegram_message_id": 456}):
        action = recovery_action_for_test()
        db = ScalarDb([action])
        previous_payload = dict(action.payload)

        with pytest.raises(PaymentTransactionWorkerError):
            recover_ambiguous_transaction_action(
                db,
                action_id=99,
                recovered_by=7,
                resolution="DELIVERED",
                reason="Owner memverifikasi delivery",
                **identity,
            )

        assert action.status == "failed"
        assert action.payload == previous_payload
        assert db.flush_count == 0


def test_manual_recovery_not_delivered_respects_retry_limit():
    from app.services.payment_transaction_worker_service import (
        PaymentTransactionWorkerError,
        recover_ambiguous_transaction_action,
    )
    from app.services.telegram_worker_service import MAX_TELEGRAM_ACTION_ATTEMPTS

    action = recovery_action_for_test(
        attempt_count=MAX_TELEGRAM_ACTION_ATTEMPTS,
    )
    db = ScalarDb([action])
    previous_payload = dict(action.payload)

    with pytest.raises(PaymentTransactionWorkerError, match="Retry limit"):
        recover_ambiguous_transaction_action(
            db,
            action_id=99,
            recovered_by=7,
            resolution="NOT_DELIVERED",
            reason="Owner memastikan pesan tidak terkirim",
        )

    assert action.status == "failed"
    assert action.payload == previous_payload
    assert db.flush_count == 0
