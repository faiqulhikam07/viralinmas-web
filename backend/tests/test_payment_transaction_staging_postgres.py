"""B03F disposable PostgreSQL verification; never uses a development database."""

import os
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url

B03F_MARKER = os.getenv("B03F_POSTGRES_TEST")
if B03F_MARKER != "1":
    pytest.skip("B03F PostgreSQL tests require B03F_POSTGRES_TEST=1", allow_module_level=True)

_url = make_url(os.getenv("DATABASE_URL", ""))
_expected_port = int(os.getenv("B03F_POSTGRES_TEST_PORT", "5432"))
_errors: list[str] = []
if os.getenv("APP_ENV") != "test":
    _errors.append("APP_ENV must be exactly test")
if _url.drivername != "postgresql+psycopg":
    _errors.append("DATABASE_URL must use postgresql+psycopg")
if (_url.host, _url.port, _url.database, _url.username) != (
    "127.0.0.1", _expected_port, "viralinmas_b03f_test", "viralinmas_b03f"
):
    _errors.append(
        "DATABASE_URL identity must be "
        f"127.0.0.1:{_expected_port}/viralinmas_b03f_test as viralinmas_b03f"
    )
for _flag in (
    "TELEGRAM_LIVE_EXECUTION",
    "TELEGRAM_TRANSACTION_EXECUTION_ENABLED",
    "TELEGRAM_TRANSACTION_STAGING_EXECUTION_ENABLED",
    "TELEGRAM_MEMBERSHIP_EXECUTION_ENABLED",
    "TELEGRAM_BROADCAST_EXECUTION_ENABLED",
    "TELEGRAM_HEALTHCHECK_ENABLED",
):
    if os.getenv(_flag, "").strip().lower() not in {"0", "false", "no", "off"}:
        _errors.append(f"{_flag} must be explicitly false")
if _errors:
    raise RuntimeError("Unsafe B03F PostgreSQL test environment: " + "; ".join(_errors))

from app.db.session import SessionLocal, engine  # noqa: E402
from app.models import PaymentTransaction, TelegramAction, TransactionItem, VipPackage  # noqa: E402
from app.services import payment_transaction_worker_service as service  # noqa: E402


PREFIX = "b03f-"
USER_ID = 8303001
GROUP_ID = -1008303


def _payload(*, environment="staging", validated=True, manual=False):
    payload = {
        "contract_version": 2,
        "transaction_id": 0,
        "transaction_code": "B03F-UNSET",
        "decision": "approve",
        "environment": environment,
        "execution_enabled": True,
        "worker_ready": True,
        "package_ids": [0],
    }
    if validated:
        payload["staging_target_validated"] = True
    if manual:
        payload.update(
            {
                "manual_finalization_pending": True,
                "delivery_checkpoint": {
                    "manual_recovery": True,
                    "message_id": 83031,
                    "chat_id": USER_ID,
                },
            }
        )
    return payload


def _add_action(db, *, key, environment="staging", attempt_count=0, validated=True, manual=False):
    action = TelegramAction(
        action_type="payment_transaction_approve",
        bot_key="payment",
        user_id=USER_ID,
        chat_id=USER_ID,
        status="planned",
        attempt_count=attempt_count,
        idempotency_key=PREFIX + key,
        payload=_payload(environment=environment, validated=validated, manual=manual),
    )
    db.add(action)
    db.flush()
    return action


def _cleanup(db):
    db.execute(delete(TelegramAction).where(TelegramAction.idempotency_key.like(PREFIX + "%")))
    db.execute(delete(TransactionItem).where(TransactionItem.transaction_code.like("B03F-%")))
    db.execute(delete(PaymentTransaction).where(PaymentTransaction.transaction_code.like("B03F-%")))
    db.execute(delete(VipPackage).where(VipPackage.nama.like("B03F-%")))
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


def test_b03f_pg_staging_jsonb_contract_requires_metadata(db):
    valid = _add_action(db, key="jsonb-valid", validated=True)
    db.commit()
    assert db.scalar(
        select(TelegramAction.id).where(
            TelegramAction.id == valid.id,
            TelegramAction.payload.contains(
                {"environment": "staging", "execution_enabled": True,
                 "worker_ready": True, "contract_version": 2,
                 "staging_target_validated": True}
            ),
        )
    ) == valid.id
    claimed = service.claim_next_staging_transaction_action(db, worker_name="b03f-jsonb-valid")
    assert claimed.id == valid.id

    claimed.status = "completed"
    missing = _add_action(db, key="jsonb-missing-marker", validated=False)
    false_marker = _add_action(db, key="jsonb-false-marker", validated=True)
    false_marker.payload = {
        **false_marker.payload,
        "staging_target_validated": False,
    }
    db.commit()
    assert service.claim_next_staging_transaction_action(db, worker_name="b03f-jsonb-invalid") is None
    assert db.get(TelegramAction, missing.id).status == "planned"
    assert db.get(TelegramAction, false_marker.id).status == "planned"


def test_b03f_pg_production_claim_does_not_take_staging_action(db):
    action = _add_action(db, key="claim-prod-isolation", environment="staging", validated=True)
    db.commit()
    assert service.claim_next_production_transaction_action(db, worker_name="b03f-prod") is None
    assert db.get(TelegramAction, action.id).status == "planned"


def test_b03f_pg_staging_claim_does_not_take_production_action(db):
    action = _add_action(db, key="claim-stage-isolation", environment="production", validated=False)
    db.commit()
    assert service.claim_next_staging_transaction_action(db, worker_name="b03f-stage") is None
    assert db.get(TelegramAction, action.id).status == "planned"


def test_b03f_pg_skip_locked_claims_two_rows_without_collision(db):
    first = _add_action(db, key="skip-two-a")
    second = _add_action(db, key="skip-two-b")
    db.commit()
    session_a = SessionLocal()
    session_b = SessionLocal()
    try:
        claimed_a = service.claim_next_staging_transaction_action(session_a, worker_name="b03f-a")
        claimed_b = service.claim_next_staging_transaction_action(session_b, worker_name="b03f-b")
        assert claimed_a.id == first.id
        assert claimed_b.id == second.id
    finally:
        session_b.rollback(); session_b.close()
        session_a.rollback(); session_a.close()


def test_b03f_pg_skip_locked_single_row_returns_none_for_second_session(db):
    action = _add_action(db, key="skip-single")
    db.commit()
    session_a = SessionLocal(); session_b = SessionLocal()
    try:
        assert service.claim_next_staging_transaction_action(session_a, worker_name="b03f-single-a").id == action.id
        assert service.claim_next_staging_transaction_action(session_b, worker_name="b03f-single-b") is None
    finally:
        session_b.rollback(); session_b.close()
        session_a.rollback(); session_a.close()


def test_b03f_pg_retry_cap_preserves_attempt_count(db):
    action = _add_action(db, key="retry-cap", attempt_count=service.MAX_TELEGRAM_ACTION_ATTEMPTS)
    db.commit()
    assert service.claim_next_staging_transaction_action(db, worker_name="b03f-cap") is None
    persisted = db.get(TelegramAction, action.id)
    assert persisted.attempt_count == service.MAX_TELEGRAM_ACTION_ATTEMPTS


def test_b03f_pg_manual_finalization_reclaim_preserves_cap(db):
    action = _add_action(
        db, key="manual-reclaim", attempt_count=service.MAX_TELEGRAM_ACTION_ATTEMPTS, manual=True
    )
    db.commit()
    claimed = service.claim_next_staging_transaction_action(db, worker_name="b03f-manual")
    assert claimed.id == action.id
    assert claimed.attempt_count == service.MAX_TELEGRAM_ACTION_ATTEMPTS
    assert claimed.payload["delivery_checkpoint"]["manual_recovery"] is True


def test_b03f_pg_crash_before_marker_persists_processing_without_marker(db):
    action = _add_action(db, key="crash-before-marker")
    db.commit()
    claimed = service.claim_next_staging_transaction_action(db, worker_name="b03f-crash")
    db.commit()
    observed = SessionLocal()
    try:
        persisted = observed.get(TelegramAction, claimed.id)
        assert persisted.status == "processing"
        assert "delivery_started_at" not in persisted.payload
        assert "delivery_checkpoint" not in persisted.payload
        assert service.claim_next_staging_transaction_action(observed, worker_name="b03f-reclaim") is None
    finally:
        observed.rollback(); observed.close()


def test_b03f_pg_crash_after_marker_without_checkpoint_blocks_resend(db, monkeypatch):
    action = _add_action(db, key="crash-after-marker")
    action.status = "processing"
    action.payload["delivery_started_at"] = datetime.now(timezone.utc).isoformat()
    db.commit()
    monkeypatch.setattr(service.settings, "telegram_live_execution", True)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_execution_enabled", True)
    client = Mock()
    with pytest.raises(service.PaymentTransactionAmbiguousDeliveryError):
        service.execute_transaction_decision_action(
            db, action_id=action.id, worker_name="b03f-marker", client=client,
            expected_environment="staging"
        )
    assert client.send_message.call_count == 0
    assert client.create_chat_invite_link.call_count == 0


def test_b03f_pg_recovery_flags_disabled_is_characterized_gap(db, monkeypatch):
    action = _add_action(db, key="recovery-flags")
    action.payload["transaction_id"] = 1
    action.payload["transaction_code"] = "B03F-RECOVERY"
    action.status = "failed"
    action.payload["delivery_started_at"] = datetime.now(timezone.utc).isoformat()
    action.result = {"ambiguous_delivery": True}
    db.commit()
    monkeypatch.setattr(service.settings, "telegram_live_execution", False)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_execution_enabled", False)
    with pytest.raises(service.PaymentTransactionWorkerSafetyError):
        service.recover_ambiguous_transaction_action(
            db, action_id=action.id, recovered_by=1, resolution="DELIVERED",
            reason="B03F flag characterization", telegram_message_id=1,
            telegram_chat_id=USER_ID, expected_environment="staging"
        )


def test_b03f_pg_runtime_verifier_accepts_exact_identity_without_getme(monkeypatch):
    monkeypatch.setattr(service.settings, "app_env", "staging")
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_name", engine.url.database)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_host", engine.url.host)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_port", engine.url.port)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_user", engine.url.username)
    monkeypatch.setattr(service.settings, "telegram_live_execution", True)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_execution_enabled", True)
    monkeypatch.setattr(service.settings, "telegram_payment_bot_token", SimpleNamespace(get_secret_value=lambda: "fake"))
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_expected_bot_id", 8303001)
    service.verify_staging_transaction_worker_runtime()


@pytest.mark.parametrize("field", ["database", "host", "port", "user"])
def test_b03f_pg_runtime_verifier_rejects_identity_mismatch(monkeypatch, field):
    monkeypatch.setattr(service.settings, "app_env", "staging")
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_name", engine.url.database)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_host", engine.url.host)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_port", engine.url.port)
    monkeypatch.setattr(service.settings, "telegram_transaction_staging_db_user", engine.url.username)
    values = {"database": "wrong", "host": "127.0.0.2", "port": 55433, "user": "wrong"}
    attr = {
        "database": "telegram_transaction_staging_db_name",
        "host": "telegram_transaction_staging_db_host",
        "port": "telegram_transaction_staging_db_port",
        "user": "telegram_transaction_staging_db_user",
    }[field]
    monkeypatch.setattr(service.settings, attr, values[field])
    with pytest.raises(service.PaymentTransactionWorkerSafetyError):
        service.verify_staging_transaction_worker_runtime()


def test_b03f_pg_target_toctou_revalidates_after_claim_commit(db, monkeypatch):
    allowed_link = "https://example.invalid/b03f-toctou-allowed"
    blocked_link = "https://example.invalid/b03f-toctou-blocked"
    transaction_code = "B03F-TOCTOU"

    package = VipPackage(
        nama="B03F-TOCTOU-PACKAGE",
        harga=10000,
        duration_days=30,
        group_id=GROUP_ID,
        link=allowed_link,
        is_visible=1,
    )
    db.add(package)
    db.flush()

    transaction = PaymentTransaction(
        user_id=USER_ID,
        package_type="single",
        package_label=package.nama,
        harga_bayar=10000,
        status="pending",
        transaction_code=transaction_code,
        source="self_service",
    )
    db.add(transaction)
    db.flush()

    db.add(
        TransactionItem(
            transaction_code=transaction_code,
            package_id=package.id,
            package_name_snapshot=package.nama,
            package_price_snapshot=10000,
        )
    )
    action = _add_action(db, key="target-toctou")
    action.payload = {
        **action.payload,
        "transaction_id": transaction.id,
        "transaction_code": transaction_code,
        "package_ids": [package.id],
    }
    db.commit()

    claimed = service.claim_next_staging_transaction_action(
        db,
        worker_name="b03f-target-toctou-initial",
    )
    assert claimed is not None
    assert claimed.id == action.id
    db.commit()

    package_id = int(package.id)
    transaction_id = int(transaction.id)
    action_id = int(action.id)
    claimed_attempt_count = int(claimed.attempt_count)
    monkeypatch.setattr(service.settings, "telegram_live_execution", True)
    monkeypatch.setattr(
        service.settings,
        "telegram_transaction_staging_execution_enabled",
        True,
    )
    monkeypatch.setattr(
        service.settings,
        "telegram_transaction_staging_user_ids",
        str(USER_ID),
    )
    monkeypatch.setattr(
        service.settings,
        "telegram_transaction_staging_package_ids",
        str(package_id),
    )
    monkeypatch.setattr(
        service.settings,
        "telegram_transaction_staging_chat_ids",
        str(GROUP_ID),
    )
    monkeypatch.setattr(
        service.settings,
        "telegram_transaction_staging_static_links",
        allowed_link,
    )
    monkeypatch.setattr(service, "consume_transaction_promo", lambda *args, **kwargs: False)
    monkeypatch.setattr(service, "grant_transaction_entitlements", lambda *args, **kwargs: [])

    original_commit = db.commit
    drift_injected = False

    def commit_then_drift():
        nonlocal drift_injected
        original_commit()
        if drift_injected:
            return
        drift_injected = True
        drift_db = SessionLocal()
        try:
            current_package = drift_db.get(VipPackage, package_id)
            assert current_package is not None
            current_package.link = blocked_link
            current_package.group_id = -1009999
            drift_db.commit()
        finally:
            drift_db.close()

    monkeypatch.setattr(db, "commit", commit_then_drift)
    client = Mock()
    client.send_message.return_value = {
        "message_id": 83032,
        "chat": {"id": USER_ID},
    }

    with pytest.raises(
        service.PaymentTransactionWorkerSafetyError,
        match="Static link staging",
    ):
        service.execute_approval_action(
            db,
            action_id=action_id,
            worker_name="b03f-target-toctou",
            client=client,
            expected_environment="staging",
        )

    assert drift_injected is True
    assert client.send_message.call_count == 0
    assert client.create_chat_invite_link.call_count == 0

    verify = SessionLocal()
    try:
        persisted_transaction = verify.get(PaymentTransaction, transaction_id)
        persisted_action = verify.get(TelegramAction, action_id)
        assert persisted_transaction.status == "pending"
        assert persisted_action.status == "planned"
        assert persisted_action.locked_by is None
        assert persisted_action.locked_at is None
        assert persisted_action.processed_at is None
        assert persisted_action.next_attempt_at is None
        assert persisted_action.attempt_count == claimed_attempt_count
        assert "delivery_started_at" not in persisted_action.payload
        assert "delivery_checkpoint" not in persisted_action.payload

        restored_package = verify.get(VipPackage, package_id)
        restored_package.link = allowed_link
        restored_package.group_id = GROUP_ID
        verify.commit()

        reclaimed = service.claim_next_staging_transaction_action(
            verify,
            worker_name="b03f-target-toctou-reclaimed",
        )
        assert reclaimed is not None
        assert reclaimed.id == action_id
        assert reclaimed.status == "processing"
        assert reclaimed.locked_by == "b03f-target-toctou-reclaimed"
        assert reclaimed.locked_at is not None
        assert reclaimed.attempt_count == claimed_attempt_count + 1
    finally:
        verify.close()
