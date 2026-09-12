"""B07C-D rejoin pending PostgreSQL concurrency and delivery tests.

Uses schema-level isolation within the existing PostgreSQL database.
Test data lives in schema 'b07c_test' and is cleaned up after each run.

Run with PowerShell:
    $env:APP_ENV="test"
    $env:B07_POSTGRES_TEST="1"
    pytest tests/test_rejoin_pending_postgres.py -v
"""

import os

import pytest

APP_ENV = os.getenv("APP_ENV", "")
B07_PG = os.getenv("B07_POSTGRES_TEST", "")

if APP_ENV != "test" or B07_PG != "1":
    pytest.skip(
        "B07C-D PostgreSQL tests require APP_ENV=test AND B07_POSTGRES_TEST=1",
        allow_module_level=True,
    )

from datetime import datetime, timezone
from threading import Thread

from sqlalchemy import create_engine, delete, func, select, text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    AdminRole, AdminUser, AuditLog, BotBlocklist,
    PersonalInviteLink, RejoinPending, TelegramAction,
    VipEntitlement, VipPackage,
)
from app.models.base import Base
from app.services import rejoin_pending_service as service


TEST_SCHEMA = "b07c_test"

SCHEMA_ERROR = None
try:
    _url = settings.database_url
    if not _url.startswith("postgresql"):
        SCHEMA_ERROR = "Requires PostgreSQL dialect"
    _engine_for_check = create_engine(_url, connect_args={"connect_timeout": 5})
    with _engine_for_check.connect() as _conn:
        _conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {TEST_SCHEMA}"))
        _conn.commit()
    _engine_for_check.dispose()
except Exception as exc:
    SCHEMA_ERROR = str(exc)

if SCHEMA_ERROR:
    pytest.skip(f"Schema setup failed: {SCHEMA_ERROR}", allow_module_level=True)


def _make_schema_engine():
    url = settings.database_url
    eng = create_engine(url, connect_args={"connect_timeout": 10})
    return eng


def _setup_schema(eng):
    with eng.connect() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
        conn.execute(text(f"CREATE SCHEMA {TEST_SCHEMA}"))
        conn.commit()
    schema_eng = eng.execution_options(
        schema_translate_map={None: TEST_SCHEMA}
    )
    Base.metadata.create_all(schema_eng)


def _teardown_schema(eng):
    with eng.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {TEST_SCHEMA} CASCADE"))
    eng.dispose()


def _make_session(eng):
    schema_eng = eng.execution_options(
        schema_translate_map={None: TEST_SCHEMA}
    )
    conn = schema_eng.connect()
    session = Session(bind=conn, expire_on_commit=False)
    return session


OWNER_ID = 9707
USER_ID = 970701
PACKAGE_ID = 97071
CHAT_ID = -100970701
PREFIX = "b07c-pg-"


def _cleanup(session):
    session.execute(delete(AuditLog).where(AuditLog.resource_id.in_([str(USER_ID), str(USER_ID + 1), str(USER_ID + 2)])))
    session.execute(delete(TelegramAction).where(TelegramAction.user_id.in_([USER_ID, USER_ID + 1, USER_ID + 2])))
    session.execute(delete(PersonalInviteLink).where(PersonalInviteLink.user_id.in_([USER_ID, USER_ID + 1, USER_ID + 2])))
    session.execute(delete(RejoinPending).where(RejoinPending.user_id.in_([USER_ID, USER_ID + 1, USER_ID + 2])))
    session.execute(delete(BotBlocklist).where(BotBlocklist.user_id.in_([USER_ID, USER_ID + 1, USER_ID + 2])))
    session.execute(delete(VipEntitlement).where(VipEntitlement.user_id.in_([USER_ID, USER_ID + 1, USER_ID + 2])))
    session.execute(delete(VipPackage).where(VipPackage.id == PACKAGE_ID))
    session.execute(delete(AdminUser).where(AdminUser.id == OWNER_ID))
    session.commit()


@pytest.fixture
def seeded():
    eng = _make_schema_engine()
    _setup_schema(eng)
    session = _make_session(eng)
    try:
        session.add_all([
            AdminUser(
                id=OWNER_ID, username=f"{PREFIX}owner",
                password_hash="local-test-only",
                role=AdminRole.OWNER, is_active=True,
            ),
            VipPackage(
                id=PACKAGE_ID, nama=f"{PREFIX}pkg",
                harga=1000, duration_days=30,
                group_id=CHAT_ID, is_visible=1,
            ),
            VipEntitlement(
                user_id=USER_ID, package_id=PACKAGE_ID,
                status="active", source="transaction",
            ),
        ])
        session.commit()
        yield session
    finally:
        session.close()
        _teardown_schema(eng)


def _seed_pending(session, user_id):
    session.add(RejoinPending(
        user_id=user_id,
        data={
            "package_id": PACKAGE_ID,
            "status": "pending",
            "reason": f"rejoin-{user_id}",
            "requested_at": datetime.now(timezone.utc).isoformat(),
        },
    ))
    session.commit()


class TestConcurrentApproval:
    def test_two_approvals_same_request(self, seeded):
        eng = _make_schema_engine()
        db1 = _make_session(eng)
        db2 = _make_session(eng)
        try:
            _seed_pending(seeded, USER_ID)

            results = []
            errors = []

            def attempt_approve(db, label):
                try:
                    result = service.approve_rejoin(db, owner=db.get(AdminUser, OWNER_ID), user_id=USER_ID)
                    db.commit()
                    results.append(label)
                except Exception as e:
                    db.rollback()
                    errors.append((label, str(e)))

            t1 = Thread(target=attempt_approve, args=(db1, "t1"))
            t2 = Thread(target=attempt_approve, args=(db2, "t2"))
            t1.start()
            t2.start()
            t1.join(timeout=15)
            t2.join(timeout=15)

            assert len(results) == 1, f"Expected exactly 1 approval, got {len(results)}: {results} errors={errors}"

            verify = _make_session(eng)
            try:
                record = verify.scalar(select(RejoinPending).where(RejoinPending.user_id == USER_ID))
                assert record is not None
                assert record.data["status"] == "approved"
            finally:
                verify.close()
        finally:
            db1.close()
            db2.close()
            eng.dispose()

    def test_approve_vs_reject_same_request(self, seeded):
        eng = _make_schema_engine()
        db1 = _make_session(eng)
        db2 = _make_session(eng)
        try:
            _seed_pending(seeded, USER_ID)

            results = []

            def attempt_approve():
                try:
                    service.approve_rejoin(db1, owner=db1.get(AdminUser, OWNER_ID), user_id=USER_ID)
                    db1.commit()
                    results.append("approve")
                except Exception:
                    db1.rollback()
                    results.append("approve-error")

            def attempt_reject():
                try:
                    service.reject_rejoin(db2, owner=db2.get(AdminUser, OWNER_ID), user_id=USER_ID, reason="test conflict")
                    db2.commit()
                    results.append("reject")
                except Exception:
                    db2.rollback()
                    results.append("reject-error")

            t1 = Thread(target=attempt_approve)
            t2 = Thread(target=attempt_reject)
            t1.start()
            t2.start()
            t1.join(timeout=15)
            t2.join(timeout=15)

            success_results = [r for r in results if r in ("approve", "reject")]
            assert len(success_results) == 1, f"Expected exactly 1 decision, got {success_results}"

            verify = _make_session(eng)
            try:
                record = verify.scalar(select(RejoinPending).where(RejoinPending.user_id == USER_ID))
                assert record is not None
                assert record.data["status"] in ("approved", "rejected")
            finally:
                verify.close()
        finally:
            db1.close()
            db2.close()
            eng.dispose()


class TestRowLockBehavior:
    def test_second_approve_waits_for_lock(self, seeded):
        eng = _make_schema_engine()
        db1 = _make_session(eng)
        db2 = _make_session(eng)
        try:
            _seed_pending(seeded, USER_ID)

            lock_acquired = []

            def slow_approve():
                try:
                    record = service.load_rejoin_request(db1, USER_ID, for_update=True)
                    lock_acquired.append(True)
                    import time
                    time.sleep(0.5)
                    db1.rollback()
                except Exception:
                    lock_acquired.append(False)

            t1 = Thread(target=slow_approve)
            t1.start()
            import time
            time.sleep(0.1)

            try:
                result = service.approve_rejoin(db2, owner=db2.get(AdminUser, OWNER_ID), user_id=USER_ID)
                db2.commit()
                assert result["status"] == "approved"
            finally:
                t1.join(timeout=5)
        finally:
            db1.close()
            db2.close()
            eng.dispose()


class TestAtomicity:
    def test_approval_creates_action_and_audit(self, seeded):
        eng = _make_schema_engine()
        try:
            _seed_pending(seeded, USER_ID)
            result = service.approve_rejoin(seeded, owner=seeded.get(AdminUser, OWNER_ID), user_id=USER_ID)
            seeded.commit()

            assert result["telegram_action_id"] is not None

            verify = _make_session(eng)
            try:
                tg = verify.get(TelegramAction, result["telegram_action_id"])
                assert tg is not None
                assert tg.action_type == "membership_restore"
                assert tg.membership_action == "restore"
                assert tg.payload.get("source") == "rejoin_approve"

                record = verify.scalar(select(RejoinPending).where(RejoinPending.user_id == USER_ID))
                assert record.data["status"] == "approved"
            finally:
                verify.close()
        finally:
            eng.dispose()

    def test_rejection_creates_audit_only(self, seeded):
        eng = _make_schema_engine()
        try:
            _seed_pending(seeded, USER_ID)
            result = service.reject_rejoin(
                seeded, owner=seeded.get(AdminUser, OWNER_ID),
                user_id=USER_ID, reason="Tidak memenuhi syarat rejoin.",
            )
            seeded.commit()

            verify = _make_session(eng)
            try:
                assert _count(verify, PersonalInviteLink) == 0
                assert _count(verify, TelegramAction) == 0

                audit = verify.scalar(
                    select(AuditLog).where(AuditLog.action == "payment.rejoin.reject")
                )
                assert audit is not None
                assert str(USER_ID) in str(audit.resource_id)
            finally:
                verify.close()
        finally:
            eng.dispose()

    def test_no_promo_table_changes(self, seeded):
        eng = _make_schema_engine()
        try:
            _seed_pending(seeded, USER_ID)
            service.approve_rejoin(seeded, owner=seeded.get(AdminUser, OWNER_ID), user_id=USER_ID)
            seeded.commit()

            verify = _make_session(eng)
            try:
                from app.models import Promo, PromoReservation, PaymentTransaction
                assert _count(verify, Promo) == 0
                assert _count(verify, PromoReservation) == 0
                assert _count(verify, PaymentTransaction) == 0
            finally:
                verify.close()
        finally:
            eng.dispose()

    def test_expires_at_unchanged_after_approval(self, seeded):
        eng = _make_schema_engine()
        try:
            _seed_pending(seeded, USER_ID)
            service.approve_rejoin(seeded, owner=seeded.get(AdminUser, OWNER_ID), user_id=USER_ID)
            seeded.commit()

            verify = _make_session(eng)
            try:
                entitlement = verify.scalar(
                    select(VipEntitlement).where(VipEntitlement.user_id == USER_ID)
                )
                assert entitlement is not None
                assert entitlement.expires_at is None
            finally:
                verify.close()
        finally:
            eng.dispose()

    def test_no_placeholder_link_persisted(self, seeded):
        eng = _make_schema_engine()
        try:
            _seed_pending(seeded, USER_ID)
            service.approve_rejoin(seeded, owner=seeded.get(AdminUser, OWNER_ID), user_id=USER_ID)
            seeded.commit()

            verify = _make_session(eng)
            try:
                invites = list(verify.scalars(
                    select(PersonalInviteLink).where(
                        PersonalInviteLink.user_id == USER_ID,
                    )
                ).all())
                for invite in invites:
                    assert not invite.invite_link.startswith("rejoin-pending-"), \
                        f"Placeholder link persisted: {invite.invite_link}"
            finally:
                verify.close()
        finally:
            eng.dispose()


class TestBlocklistDuringApproval:
    def test_blocked_user_cannot_approve(self, seeded):
        try:
            _seed_pending(seeded, USER_ID)
            seeded.add(BotBlocklist(
                user_id=USER_ID, reason="block during test",
                is_blocked=True, blocked_by=OWNER_ID,
            ))
            seeded.commit()

            with pytest.raises(service.RejoinPendingConflictError) as exc_info:
                service.approve_rejoin(seeded, owner=seeded.get(AdminUser, OWNER_ID), user_id=USER_ID)
            assert any("diblokir" in b for b in exc_info.value.blockers)
        finally:
            pass


class TestIdempotencyPerCycle:
    def test_same_cycle_same_action(self, seeded):
        eng = _make_schema_engine()
        try:
            _seed_pending(seeded, USER_ID)
            r1 = service.approve_rejoin(seeded, owner=seeded.get(AdminUser, OWNER_ID), user_id=USER_ID)
            seeded.commit()
            assert r1["telegram_action_id"] is not None

            db2 = _make_session(eng)
            try:
                with pytest.raises(service.RejoinPendingConflictError):
                    service.approve_rejoin(db2, owner=db2.get(AdminUser, OWNER_ID), user_id=USER_ID)
            finally:
                db2.close()
        finally:
            eng.dispose()


def _count(session, model):
    return int(session.scalar(select(func.count()).select_from(model)) or 0)
