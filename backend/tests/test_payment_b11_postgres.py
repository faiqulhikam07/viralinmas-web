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
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy import delete, select

from b11_postgres_guard import assert_safe_b11_test_database  # noqa: E402


if os.getenv("B11_POSTGRES_TEST") != "1":
    pytest.skip(
        "B11 PostgreSQL tests require B11_POSTGRES_TEST=1",
        allow_module_level=True,
    )

# Fail-closed identity guard: APP_ENV, PostgreSQL dialect, loopback host,
# pinned test port, database, user and every Telegram execution flag.
assert_safe_b11_test_database()

from app.core.config import settings as app_settings
from app.db.session import SessionLocal, engine
from app.models import (
    AuditLog,
    PaymentTransaction,
    TelegramAction,
    TransactionItem,
    VipEntitlement,
    VipPackage,
)
from app.services import payment_transaction_staging_guard as staging_guard
from app.services import payment_transaction_worker_service as tx_service
from scripts import seed_b11_transaction_staging_reject as staging_seeder
from scripts import verify_b11_staging_reject as staging_verifier


PREFIX = "b11c-"
USER_ID = 9111001
GROUP_ID = -100911

# B11D staging execution pack fixtures live in their own user namespace so
# they can never collide with the production-contract claim tests above.
STAGING_USER_ID = 9112001
STAGING_FIXTURE_KEY = "one"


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
    # B11D staging execution pack fixtures use a separate namespace.
    db.execute(
        delete(VipEntitlement).where(VipEntitlement.user_id == STAGING_USER_ID)
    )
    db.execute(
        delete(TelegramAction).where(TelegramAction.idempotency_key.like(PREFIX + "%"))
    )
    db.execute(
        delete(TelegramAction).where(
            TelegramAction.idempotency_key.like("b11-staging:%")
        )
    )
    db.execute(
        delete(TransactionItem).where(TransactionItem.transaction_code.like("B11C-%"))
    )
    db.execute(
        delete(TransactionItem).where(
            TransactionItem.transaction_code.like("B11-STAGING-REJECT-%")
        )
    )
    db.execute(
        delete(PaymentTransaction).where(
            PaymentTransaction.transaction_code.like("B11C-%")
        )
    )
    db.execute(
        delete(PaymentTransaction).where(
            PaymentTransaction.transaction_code.like("B11-STAGING-REJECT-%")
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


# =====================================================
# B11D STAGING EXECUTION PACK (seed / verify / rerun)
# =====================================================


def _staging_package(db, *, suffix="staging", **overrides):
    values = {
        "nama": f"{PREFIX}{suffix}",
        "harga": 50000,
        "duration_days": None,
        "group_id": GROUP_ID,
        "link": None,
        "is_visible": 1,
    }
    values.update(overrides)
    package = VipPackage(**values)
    db.add(package)
    db.flush()
    return package


@pytest.fixture
def staging_armed(monkeypatch):
    """Arm the staging execution contract on the shared settings object."""
    monkeypatch.setattr(app_settings, "app_env", "staging")
    monkeypatch.setattr(app_settings, "telegram_live_execution", True)
    monkeypatch.setattr(
        app_settings, "telegram_transaction_staging_execution_enabled", True
    )
    monkeypatch.setattr(
        app_settings, "telegram_transaction_staging_expected_bot_id", 987654
    )
    monkeypatch.setattr(
        app_settings,
        "telegram_payment_bot_token",
        SimpleNamespace(get_secret_value=lambda: "dummy-staging-token"),
    )
    monkeypatch.setattr(
        app_settings,
        "telegram_transaction_staging_db_name",
        engine.url.database,
    )
    monkeypatch.setattr(
        app_settings,
        "telegram_transaction_staging_db_host",
        engine.url.host,
    )
    monkeypatch.setattr(
        app_settings,
        "telegram_transaction_staging_db_port",
        engine.url.port,
    )
    monkeypatch.setattr(
        app_settings,
        "telegram_transaction_staging_db_user",
        engine.url.username,
    )
    monkeypatch.setattr(
        app_settings, "payment_import_production_database", "viralinmas_production"
    )
    return app_settings


def _arm_staging_allowlists(
    monkeypatch,
    *,
    user_id=STAGING_USER_ID,
    package_id,
    chat_ids=None,
    static_links=None,
):
    monkeypatch.setattr(
        app_settings, "telegram_transaction_staging_user_ids", str(user_id)
    )
    monkeypatch.setattr(
        app_settings, "telegram_transaction_staging_package_ids", str(package_id)
    )
    monkeypatch.setattr(
        app_settings,
        "telegram_transaction_staging_chat_ids",
        str(GROUP_ID) if chat_ids is None else chat_ids,
    )
    monkeypatch.setattr(
        app_settings,
        "telegram_transaction_staging_static_links",
        "" if static_links is None else static_links,
    )


def _seed_staging_fixture(db, package, *, fixture_key=STAGING_FIXTURE_KEY):
    return staging_seeder.seed_staging_reject_fixture(
        db=db,
        settings_obj=app_settings,
        engine_url=engine.url,
        user_id=STAGING_USER_ID,
        package_id=package.id,
        fixture_key=fixture_key,
    )


def _count(db, model, *criteria):
    return len(list(db.scalars(select(model).where(*criteria)).all()))


def test_b11_staging_seed_creates_exactly_one_pending_fixture(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="seed")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    result = _seed_staging_fixture(db, package)
    assert result["created"] is True
    code = result["transaction_code"]
    assert code.startswith("B11-STAGING-REJECT-")

    transaction = db.scalar(
        select(PaymentTransaction).where(
            PaymentTransaction.transaction_code == code
        )
    )
    assert transaction is not None
    assert transaction.status == "pending"
    assert transaction.user_id == STAGING_USER_ID

    items = list(
        db.scalars(
            select(TransactionItem).where(
                TransactionItem.transaction_code == code
            )
        ).all()
    )
    assert len(items) == 1
    assert items[0].package_id == package.id

    actions = list(
        db.scalars(
            select(TelegramAction).where(
                TelegramAction.idempotency_key
                == staging_seeder.fixture_idempotency_key(STAGING_FIXTURE_KEY)
            )
        ).all()
    )
    assert len(actions) == 1
    action = actions[0]
    assert action.action_type == "payment_transaction_reject"
    assert action.status == "planned"
    assert action.payload["environment"] == "staging"
    assert action.payload["decision"] == "reject"
    assert action.payload["staging_target_validated"] is True
    assert action.payload["execution_enabled"] is True
    assert action.payload["worker_ready"] is True
    assert action.payload[staging_seeder.STAGING_MARKER] == STAGING_FIXTURE_KEY

    assert (
        _count(
            db,
            VipEntitlement,
            VipEntitlement.user_id == STAGING_USER_ID,
        )
        == 0
    )


def test_b11_staging_seed_is_idempotent_for_same_fixture(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="idempotent")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    first = _seed_staging_fixture(db, package)
    second = _seed_staging_fixture(db, package)

    assert first["created"] is True
    assert second["created"] is False
    assert second["transaction_id"] == first["transaction_id"]
    assert second["action_id"] == first["action_id"]

    code = first["transaction_code"]
    assert (
        _count(
            db,
            PaymentTransaction,
            PaymentTransaction.transaction_code == code,
        )
        == 1
    )
    assert (
        _count(
            db,
            TransactionItem,
            TransactionItem.transaction_code == code,
        )
        == 1
    )
    assert (
        _count(
            db,
            TelegramAction,
            TelegramAction.idempotency_key
            == staging_seeder.fixture_idempotency_key(STAGING_FIXTURE_KEY),
        )
        == 1
    )
    assert (
        _count(
            db,
            VipEntitlement,
            VipEntitlement.user_id == STAGING_USER_ID,
        )
        == 0
    )


def test_b11_staging_seeded_fixture_is_claimable(db, staging_armed, monkeypatch):
    package = _staging_package(db, suffix="claimable")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)

    claimed = tx_service.claim_next_staging_transaction_action(
        db, worker_name="b11-staging-claim"
    )
    assert claimed is not None
    assert claimed.id == seeded["action_id"]
    db.rollback()


def test_b11_staging_controlled_reject_exit_gate(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="gate")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    action_id = seeded["action_id"]
    code = seeded["transaction_code"]

    claimed = tx_service.claim_next_staging_transaction_action(
        db, worker_name="b11-staging-1"
    )
    assert claimed is not None
    assert claimed.id == action_id
    db.commit()

    client = _fake_client()
    result = tx_service.execute_transaction_decision_action(
        db,
        action_id=action_id,
        worker_name="b11-staging-1",
        client=client,
        expected_environment="staging",
    )
    assert result["transaction_status"] == "rejected"
    assert client.send_message.call_count == 1

    report = staging_verifier.verify_staging_reject(
        db, transaction_code=code
    )
    assert report["failed"] == []
    assert report["ok"] is True
    assert report["transaction_status"] == "rejected"
    assert report["action_status"] == "completed"
    assert report["audit_count"] == 1
    assert report["entitlement_count"] == 0
    assert report["completed_at_present"] is True
    assert report["last_error_present"] is False


# ---- rerun safety proof (Slice D) ----


def test_b11_staging_finalized_reject_is_not_reclaimable(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="rerun-claim")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    action_id = seeded["action_id"]

    tx_service.claim_next_staging_transaction_action(db, worker_name="b11-rerun-1")
    db.commit()
    tx_service.execute_transaction_decision_action(
        db,
        action_id=action_id,
        worker_name="b11-rerun-1",
        client=_fake_client(),
        expected_environment="staging",
    )

    assert (
        tx_service.claim_next_staging_transaction_action(
            db, worker_name="b11-rerun-2"
        )
        is None
    )
    assert (
        tx_service.claim_next_staging_transaction_action(
            db, worker_name="b11-rerun-3"
        )
        is None
    )


def test_b11_staging_worker_rerun_sends_nothing_and_duplicates_nothing(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="rerun-send")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    action_id = seeded["action_id"]
    code = seeded["transaction_code"]

    tx_service.claim_next_staging_transaction_action(db, worker_name="b11-dup-1")
    db.commit()
    first_client = _fake_client()
    tx_service.execute_transaction_decision_action(
        db,
        action_id=action_id,
        worker_name="b11-dup-1",
        client=first_client,
        expected_environment="staging",
    )
    assert first_client.send_message.call_count == 1

    second_client = _fake_client()
    with pytest.raises(tx_service.PaymentTransactionWorkerError):
        tx_service.execute_transaction_decision_action(
            db,
            action_id=action_id,
            worker_name="b11-dup-2",
            client=second_client,
            expected_environment="staging",
        )
    assert second_client.send_message.call_count == 0

    report = staging_verifier.verify_staging_reject(db, transaction_code=code)
    assert report["ok"] is True
    assert report["audit_count"] == 1
    assert report["entitlement_count"] == 0
    assert report["transaction_status"] == "rejected"
    assert (
        _count(
            db,
            VipEntitlement,
            VipEntitlement.user_id == STAGING_USER_ID,
        )
        == 0
    )


# ---- exit-gate verifier negative cases ----


def test_b11_staging_verifier_fails_when_transaction_not_rejected(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="v-pending")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)

    report = staging_verifier.verify_staging_reject(
        db, transaction_code=seeded["transaction_code"]
    )
    assert report["ok"] is False
    assert "transaction_rejected" in report["failed"]


def test_b11_staging_verifier_fails_when_action_not_completed(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="v-planned")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)

    report = staging_verifier.verify_staging_reject(
        db, transaction_code=seeded["transaction_code"]
    )
    assert report["ok"] is False
    assert "reject_action_completed" in report["failed"]


def _complete_staging_reject(db, package):
    seeded = _seed_staging_fixture(db, package)
    action_id = seeded["action_id"]
    tx_service.claim_next_staging_transaction_action(db, worker_name="b11-neg")
    db.commit()
    tx_service.execute_transaction_decision_action(
        db,
        action_id=action_id,
        worker_name="b11-neg",
        client=_fake_client(),
        expected_environment="staging",
    )
    return seeded


def test_b11_staging_verifier_fails_when_finalize_audit_missing(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="v-noaudit")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _complete_staging_reject(db, package)
    db.execute(
        delete(AuditLog).where(
            AuditLog.action == staging_verifier.REJECT_FINALIZE_AUDIT,
            AuditLog.resource_id == str(seeded["transaction_id"]),
        )
    )
    db.commit()

    report = staging_verifier.verify_staging_reject(
        db, transaction_code=seeded["transaction_code"]
    )
    assert report["ok"] is False
    assert "reject_finalize_audit_exactly_once" in report["failed"]


def test_b11_staging_verifier_fails_on_duplicate_finalize_audit(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="v-dupaudit")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _complete_staging_reject(db, package)
    db.add(
        AuditLog(
            admin_user_id=None,
            action=staging_verifier.REJECT_FINALIZE_AUDIT,
            resource_type="payment_transaction",
            resource_id=str(seeded["transaction_id"]),
            description="duplicate finalize audit",
            details={},
        )
    )
    db.commit()

    report = staging_verifier.verify_staging_reject(
        db, transaction_code=seeded["transaction_code"]
    )
    assert report["ok"] is False
    assert "reject_finalize_audit_exactly_once" in report["failed"]


def test_b11_staging_verifier_fails_when_entitlement_exists(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="v-ent")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _complete_staging_reject(db, package)
    db.add(
        VipEntitlement(
            user_id=STAGING_USER_ID,
            package_id=package.id,
            source="transaction",
            source_ref="B11-STAGING-REJECT-extra",
            status="active",
        )
    )
    db.commit()

    report = staging_verifier.verify_staging_reject(
        db, transaction_code=seeded["transaction_code"]
    )
    assert report["ok"] is False
    assert "entitlement_absent" in report["failed"]


# =====================================================
# A — EXISTING FIXTURE INTEGRITY
# =====================================================


def _snapshot_rows(db, seeded):
    """Row counts belonging to this fixture, at this moment."""
    return {
        "transactions": _count(
            db,
            PaymentTransaction,
            PaymentTransaction.transaction_code == seeded["transaction_code"],
        ),
        "items": _count(
            db,
            TransactionItem,
            TransactionItem.transaction_code == seeded["transaction_code"],
        ),
        "actions": _count(
            db,
            TelegramAction,
            TelegramAction.payload.contains(
                {"transaction_id": seeded["transaction_id"]}
            ),
        ),
        "entitlements": _count(
            db,
            VipEntitlement,
            VipEntitlement.user_id == STAGING_USER_ID,
        ),
    }


def _assert_reseed_refused(db, package, seeded, *, fixture_key=STAGING_FIXTURE_KEY):
    """A broken fixture must be refused AND leave zero new rows behind."""
    before = _snapshot_rows(db, seeded)

    with pytest.raises(staging_seeder.StagingSeedError):
        staging_seeder.seed_staging_reject_fixture(
            db=db,
            settings_obj=app_settings,
            engine_url=engine.url,
            user_id=STAGING_USER_ID,
            package_id=package.id,
            fixture_key=fixture_key,
        )

    assert _snapshot_rows(db, seeded) == before


def test_b11_staging_valid_existing_fixture_is_accepted(db, staging_armed, monkeypatch):
    package = _staging_package(db, suffix="exist-valid")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)

    assert _snapshot_rows(db, seeded) == {
        "transactions": 1,
        "items": 1,
        "actions": 1,
        "entitlements": 0,
    }

    again = _seed_staging_fixture(db, package)
    assert again["created"] is False
    assert again["transaction_id"] == seeded["transaction_id"]
    assert again["action_id"] == seeded["action_id"]


def test_b11_staging_existing_fixture_missing_item_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-noitem")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    db.execute(
        delete(TransactionItem).where(
            TransactionItem.transaction_code == seeded["transaction_code"]
        )
    )
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_duplicate_item_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-dupitem")
    other_package = _staging_package(db, suffix="exist-dupitem-2")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    db.add(
        TransactionItem(
            transaction_code=seeded["transaction_code"],
            package_id=other_package.id,
            package_name_snapshot="duplicate",
            package_price_snapshot=1,
        )
    )
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_wrong_package_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-wrongpkg")
    other_package = _staging_package(db, suffix="exist-wrongpkg-2")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    db.execute(
        delete(TransactionItem).where(
            TransactionItem.transaction_code == seeded["transaction_code"]
        )
    )
    db.add(
        TransactionItem(
            transaction_code=seeded["transaction_code"],
            package_id=other_package.id,
            package_name_snapshot="wrong",
            package_price_snapshot=1,
        )
    )
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_missing_action_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-noaction")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    db.execute(
        delete(TelegramAction).where(
            TelegramAction.payload.contains(
                {"transaction_id": seeded["transaction_id"]}
            )
        )
    )
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_duplicate_action_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-dupa")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    db.add(
        TelegramAction(
            action_type="payment_transaction_reject",
            bot_key="payment",
            user_id=STAGING_USER_ID,
            status="planned",
            attempt_count=0,
            idempotency_key="b11-staging:foreign:dup",
            payload={
                "transaction_id": seeded["transaction_id"],
                "environment": "staging",
                "decision": "reject",
            },
        )
    )
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_wrong_action_type_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-wrongtype")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    action = db.get(TelegramAction, seeded["action_id"])
    action.action_type = "payment_transaction_approve"
    db.commit()

    with pytest.raises(staging_seeder.StagingSeedError, match="action_type_reject"):
        _seed_staging_fixture(db, package)


def test_b11_staging_existing_fixture_wrong_environment_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-env")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    action = db.get(TelegramAction, seeded["action_id"])
    action.payload = {**action.payload, "environment": "production"}
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_missing_marker_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-marker")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    action = db.get(TelegramAction, seeded["action_id"])
    payload = dict(action.payload)
    payload.pop(staging_seeder.STAGING_MARKER, None)
    action.payload = payload
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_wrong_payload_identity_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-payloadid")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    action = db.get(TelegramAction, seeded["action_id"])
    action.payload = {**action.payload, "transaction_code": "B11-STAGING-REJECT-other"}
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_wrong_status_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-status")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    transaction = db.get(PaymentTransaction, seeded["transaction_id"])
    transaction.status = "approved"
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_entitlement_contamination_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-ent")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)
    db.add(
        VipEntitlement(
            user_id=STAGING_USER_ID,
            package_id=package.id,
            source="transaction",
            source_ref="B11-STAGING-REJECT-contaminate",
            status="active",
        )
    )
    db.commit()

    _assert_reseed_refused(db, package, seeded)


def test_b11_staging_existing_fixture_user_mismatch_is_refused(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="exist-user")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)

    # Same fixture code, different transaction owner than requested.
    before = _snapshot_rows(db, seeded)
    with pytest.raises(staging_seeder.StagingSeedError):
        staging_seeder.seed_staging_reject_fixture(
            db=db,
            settings_obj=app_settings,
            engine_url=engine.url,
            user_id=STAGING_USER_ID + 1,
            package_id=package.id,
            fixture_key=STAGING_FIXTURE_KEY,
        )

    assert _snapshot_rows(db, seeded) == before


# =====================================================
# B — VERIFIER TARGET AUTHENTICITY
# =====================================================


def _foreign_reject_fixture(
    db,
    *,
    code,
    environment="staging",
    marker=None,
    payload_transaction_id=None,
    user_id=USER_ID,
):
    """A hand-built reject transaction that is NOT a controlled fixture."""
    package = _staging_package(db, suffix=f"foreign-{code.lower()}")
    transaction = PaymentTransaction(
        user_id=user_id,
        package_type="single",
        package_label="Foreign",
        harga_bayar=1000,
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
            package_name_snapshot="Foreign",
            package_price_snapshot=1000,
        )
    )
    db.flush()

    payload = {
        "contract_version": 2,
        "transaction_id": (
            transaction.id
            if payload_transaction_id is None
            else payload_transaction_id
        ),
        "transaction_code": code,
        "decision": "reject",
        "environment": environment,
        "execution_enabled": True,
        "worker_ready": True,
        "staging_target_validated": True,
        "package_ids": [package.id],
    }
    if marker is not None:
        payload[staging_seeder.STAGING_MARKER] = marker

    db.add(
        TelegramAction(
            action_type="payment_transaction_reject",
            bot_key="payment",
            user_id=user_id,
            status="planned",
            attempt_count=0,
            idempotency_key=f"b11-staging:foreign:{code}",
            payload=payload,
        )
    )
    db.commit()
    return transaction


def test_b11_verifier_refuses_non_controlled_transaction(db):
    transaction = _foreign_reject_fixture(
        db,
        code="B11C-NOTCONTROLLED",
        marker="not-controlled",
    )

    with pytest.raises(staging_verifier.StagingVerifyError, match="controlled_fixture_prefix"):
        staging_verifier.verify_staging_reject(
            db, transaction_id=transaction.id
        )


def test_b11_verifier_refuses_controlled_prefix_without_marker(db):
    transaction = _foreign_reject_fixture(
        db,
        code="B11-STAGING-REJECT-nomarker",
        marker=None,
    )

    with pytest.raises(staging_verifier.StagingVerifyError, match="controlled_fixture_marker"):
        staging_verifier.verify_staging_reject(
            db, transaction_id=transaction.id
        )


def test_b11_verifier_refuses_production_environment(db):
    transaction = _foreign_reject_fixture(
        db,
        code="B11-STAGING-REJECT-prodenv",
        environment="production",
        marker="prod-env",
    )

    with pytest.raises(staging_verifier.StagingVerifyError, match="environment_staging"):
        staging_verifier.verify_staging_reject(
            db, transaction_id=transaction.id
        )


def test_b11_verifier_refuses_mismatched_payload_transaction_id(db):
    transaction = _foreign_reject_fixture(
        db,
        code="B11-STAGING-REJECT-badid",
        marker="bad-id",
        payload_transaction_id=999999999,
    )

    with pytest.raises(staging_verifier.StagingVerifyError):
        staging_verifier.verify_staging_reject(
            db, transaction_id=transaction.id
        )


def test_b11_verifier_proceeds_for_valid_controlled_fixture(
    db, staging_armed, monkeypatch
):
    package = _staging_package(db, suffix="auth-ok")
    db.commit()
    _arm_staging_allowlists(monkeypatch, package_id=package.id)

    seeded = _seed_staging_fixture(db, package)

    report = staging_verifier.verify_staging_reject(
        db, transaction_code=seeded["transaction_code"]
    )
    assert report["target"] == "controlled_fixture"
    assert report["transaction_id"] == seeded["transaction_id"]


# =====================================================
# C — CONNECTED DATABASE IDENTITY (real PostgreSQL)
# =====================================================


def test_b11_connected_identity_matches_configured_database(db):
    with engine.connect() as connection:
        identity = staging_guard.assert_connected_staging_identity(
            connection,
            expected_database=engine.url.database,
            expected_user=engine.url.username,
        )

    assert identity.database == "viralinmas_b11_test"
    assert identity.user == "viralinmas_b11"


def test_b11_connected_identity_refuses_other_database(db):
    with engine.connect() as connection:
        with pytest.raises(staging_guard.StagingIdentityError):
            staging_guard.assert_connected_staging_identity(
                connection,
                expected_database="viralinmas_b11_staging",
                expected_user=engine.url.username,
            )


def test_b11_connected_identity_refuses_other_user(db):
    with engine.connect() as connection:
        with pytest.raises(staging_guard.StagingIdentityError):
            staging_guard.assert_connected_staging_identity(
                connection,
                expected_database=engine.url.database,
                expected_user="viralinmas_b11_staging",
            )


def test_b11_connected_identity_container_port_is_not_compared_to_host_port(db):
    """The container reports its internal 5432 while the host port is 55443."""
    with engine.connect() as connection:
        identity = staging_guard.assert_connected_staging_identity(
            connection,
            expected_database=engine.url.database,
            expected_user=engine.url.username,
        )

    assert engine.url.port == 55443
    assert identity.server_port != engine.url.port or identity.server_port == 5432
    assert identity.server_address != "8.8.8.8"