"""B09B — audience parity tests (A–P).

Uses in-memory SQLite with all relevant tables created explicitly.
Validates SQL structure via PostgreSQL dialect compilation where needed.
"""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from datetime import (
    datetime,
    timedelta,
    timezone,
)

import pytest
from unittest.mock import patch
from sqlalchemy import (
    Enum as SAEnum,
    create_engine,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.ext.compiler import compiles

from app.models import (
    AdminRole,
    AdminUser,
    AuditLog,
    BotBlocklist,
    BroadcastJob,
    BroadcastJobRecipient,
    BroadcastMediaType,
    BroadcastTemplate,
    PaymentBotAdmin,
    PaymentTransaction,
    PaymentUser,
    VipEntitlement,
    VipPackage,
)
from app.schemas.broadcast_jobs import (
    BroadcastJobPlanRequest,
)
from app.services.broadcast_jobs_service import (
    BroadcastPackageNotFoundError,
    build_recipient_query,
    create_broadcast_job,
    resolve_recipient_ids,
    serialize_broadcast_job,
)


@compiles(SAEnum, "sqlite")
def _compile_enum_sqlite(
    type_, compiler, **kw
):
    return "TEXT"


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(
    type_, compiler, **kw
):
    return "JSON"


def make_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    tables = [
        AdminUser.__table__,
        PaymentUser.__table__,
        VipPackage.__table__,
        VipEntitlement.__table__,
        PaymentTransaction.__table__,
        BotBlocklist.__table__,
        PaymentBotAdmin.__table__,
        BroadcastTemplate.__table__,
        BroadcastJob.__table__,
        BroadcastJobRecipient.__table__,
    ]

    for t in tables:
        t.create(engine, checkfirst=True)

    return engine


def make_db(engine=None):
    if engine is None:
        engine = make_engine()
    return Session(engine), engine


_counter = 0


def _next_id():
    global _counter
    _counter += 1
    return 9000 + _counter


def _seed_users(db, user_ids):
    for uid in user_ids:
        db.add(
            PaymentUser(
                user_id=uid,
                first_name=f"user_{uid}",
            )
        )
    db.flush()


def _seed_blocked(db, user_ids):
    for uid in user_ids:
        db.add(
            BotBlocklist(
                id=_next_id(),
                user_id=uid,
                reason="test block",
                is_blocked=True,
            )
        )
    db.flush()


def _seed_bot_admin(db, user_ids):
    for uid in user_ids:
        db.add(
            PaymentBotAdmin(
                id=uid,
                nama=f"bot_admin_{uid}",
            )
        )
    db.flush()


def _seed_package(db, pkg_id, name="VIP Test"):
    db.add(
        VipPackage(
            id=pkg_id,
            nama=name,
            harga=50000,
            duration_days=30,
        )
    )
    db.flush()


def _seed_entitlement(
    db, user_id, pkg_id, status="active"
):
    db.add(
        VipEntitlement(
            user_id=user_id,
            package_id=pkg_id,
            status=status,
        )
    )
    db.flush()


def _seed_pending_tx(db, user_id):
    db.add(
        PaymentTransaction(
            user_id=user_id,
            status="pending",
        )
    )
    db.flush()


def _seed_approved_tx(db, user_id):
    db.add(
        PaymentTransaction(
            user_id=user_id,
            status="approved",
            package_type="single",
            package_label="VIP Test",
        )
    )
    db.flush()


def make_template():
    return BroadcastTemplate(
        id=1,
        name="Test Template",
        media_type=BroadcastMediaType.TEXT,
        caption="Test caption",
    )


def make_owner():
    return AdminUser(
        id=1,
        username="test-owner",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )


class FakeDb:
    def __init__(
        self,
        template=None,
        existing=None,
        package_exists=False,
    ):
        self.template = template
        self._existing = existing
        self.package_exists = package_exists
        self.added = []
        self.added_many = []
        self.commits = 0
        self.rollbacks = 0
        self.flushes = 0
        self.refreshes = 0

    def scalar(self, statement):
        if self._existing is not None:
            return self._existing
        return None

    def get(self, model, key):
        if model is BroadcastTemplate:
            return self.template
        if model is VipPackage:
            if self.package_exists:
                return True
            return None
        return None

    def add(self, row):
        self.added.append(row)

    def add_all(self, rows):
        self.added_many.extend(rows)

    def flush(self):
        self.flushes += 1
        for row in self.added:
            if (
                isinstance(row, BroadcastJob)
                and row.id is None
            ):
                row.id = 99

    def commit(self):
        self.commits += 1

    def refresh(self, row):
        self.refreshes += 1


# ============================================
# A: existing all_users behavior preserved
# ============================================


def test_a_all_users_basic():
    db, engine = make_db()
    _seed_users(db, [100, 200, 300])
    db.commit()

    ids = resolve_recipient_ids(
        db, "all_users"
    )
    assert ids == [100, 200, 300]
    db.close()


# ============================================
# B: existing active_members behavior preserved
# ============================================


def test_b_active_members_uses_entitlement():
    db, engine = make_db()
    _seed_users(db, [100, 200, 300])
    _seed_package(db, 1, "VIP")
    _seed_entitlement(db, 100, 1, "active")
    _seed_entitlement(db, 200, 1, "revoked")
    db.commit()

    ids = resolve_recipient_ids(
        db, "active_members"
    )
    assert ids == [100]
    db.close()


def test_b_active_members_excludes_expired():
    db, engine = make_db()
    _seed_users(db, [100, 200])
    _seed_package(db, 1)

    db.add(
        VipEntitlement(
            user_id=100,
            package_id=1,
            status="active",
            expires_at=None,
        )
    )
    db.add(
        VipEntitlement(
            user_id=200,
            package_id=1,
            status="active",
            expires_at=(
                datetime.now(timezone.utc)
                - timedelta(days=1)
            ),
        )
    )
    db.commit()

    ids = resolve_recipient_ids(
        db, "active_members"
    )
    assert ids == [100]
    db.close()


# ============================================
# C: package-specific audience selects
#     intended current members
# ============================================


def test_c_package_audience_selects_active():
    db, engine = make_db()
    _seed_users(db, [100, 200, 300])
    _seed_package(db, 1, "VIP A")
    _seed_package(db, 2, "VIP B")
    _seed_entitlement(db, 100, 1, "active")
    _seed_entitlement(db, 200, 1, "revoked")
    _seed_entitlement(db, 300, 2, "active")
    db.commit()

    ids = resolve_recipient_ids(
        db, "package", package_id=1
    )
    assert ids == [100]
    db.close()


def test_c_package_audience_never_expired():
    db, engine = make_db()
    _seed_users(db, [100, 200])
    _seed_package(db, 1)

    db.add(
        VipEntitlement(
            user_id=100,
            package_id=1,
            status="active",
            expires_at=None,
        )
    )
    db.add(
        VipEntitlement(
            user_id=200,
            package_id=1,
            status="active",
            expires_at=(
                datetime.now(timezone.utc)
                - timedelta(hours=1)
            ),
        )
    )
    db.commit()

    ids = resolve_recipient_ids(
        db, "package", package_id=1
    )
    assert ids == [100]
    db.close()


# ============================================
# D: package audience deduplicates users
# ============================================


def test_d_package_deduplicates():
    db, engine = make_db()
    _seed_users(db, [100])
    _seed_package(db, 1)
    _seed_package(db, 2, "VIP B")
    _seed_entitlement(db, 100, 1, "active")
    _seed_entitlement(db, 100, 2, "active")
    db.commit()

    ids_1 = resolve_recipient_ids(
        db, "package", package_id=1
    )
    ids_2 = resolve_recipient_ids(
        db, "package", package_id=2
    )
    assert ids_1 == [100]
    assert ids_2 == [100]

    all_uids = set(ids_1 + ids_2)
    assert len(all_uids) == 1
    db.close()


# ============================================
# E: package audience excludes blocklisted
# ============================================


def test_e_package_excludes_blocked():
    db, engine = make_db()
    _seed_users(db, [100, 200])
    _seed_package(db, 1)
    _seed_entitlement(db, 100, 1, "active")
    _seed_entitlement(db, 200, 1, "active")
    _seed_blocked(db, [200])
    db.commit()

    ids = resolve_recipient_ids(
        db, "package", package_id=1
    )
    assert ids == [100]
    db.close()


# ============================================
# F: package audience excludes staff
# ============================================


def test_f_package_excludes_staff():
    db, engine = make_db()
    _seed_users(db, [100, 200])
    _seed_package(db, 1)
    _seed_entitlement(db, 100, 1, "active")
    _seed_entitlement(db, 200, 1, "active")
    _seed_bot_admin(db, [200])
    db.commit()

    ids = resolve_recipient_ids(
        db, "package", package_id=1
    )
    assert ids == [100]
    db.close()


# ============================================
# G: nonexistent package fails closed
# ============================================


def test_g_nonexistent_package_empty():
    db, engine = make_db()
    _seed_users(db, [100])
    db.commit()

    ids = resolve_recipient_ids(
        db, "package", package_id=999
    )
    assert ids == []
    db.close()


def test_g_nonexistent_package_plan_404():
    db = FakeDb(
        template=make_template(),
        package_exists=False,
    )

    payload = BroadcastJobPlanRequest(
        template_id=1,
        audience="package",
        audience_package_id=999,
        reason="test nonexistent pkg",
        idempotency_key="pkg-404-test-1234",
        confirmation="PLAN",
    )

    with pytest.raises(
        BroadcastPackageNotFoundError
    ):
        create_broadcast_job(
            db=db,
            owner=make_owner(),
            payload=payload,
        )


# ============================================
# H: pending audience selects pending tx
# ============================================


def test_h_pending_selects_pending_tx():
    db, engine = make_db()
    _seed_users(db, [100, 200, 300])
    _seed_pending_tx(db, 100)
    _seed_approved_tx(db, 200)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )
    assert ids == [100]
    db.close()


# ============================================
# I: pending audience deduplicates users
# ============================================


def test_i_pending_deduplicates():
    db, engine = make_db()
    _seed_users(db, [100, 200])
    _seed_pending_tx(db, 100)
    _seed_pending_tx(db, 200)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )
    assert len(ids) == 2
    assert len(set(ids)) == 2
    db.close()


# ============================================
# J: pending audience excludes blocklist
# ============================================


def test_j_pending_excludes_blocked():
    db, engine = make_db()
    _seed_users(db, [100, 200])
    _seed_pending_tx(db, 100)
    _seed_pending_tx(db, 200)
    _seed_blocked(db, [200])
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )
    assert ids == [100]
    db.close()


# ============================================
# K: pending audience excludes staff
# ============================================


def test_k_pending_excludes_staff():
    db, engine = make_db()
    _seed_users(db, [100, 200])
    _seed_pending_tx(db, 100)
    _seed_pending_tx(db, 200)
    _seed_bot_admin(db, [200])
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )
    assert ids == [100]
    db.close()


# ============================================
# L: invalid/null/nonpositive user IDs filtered
# ============================================


def test_l_filters_nonpositive_user_ids():
    db, engine = make_db()
    _seed_users(db, [100])
    _seed_users(db, [0])
    _seed_users(db, [-5])
    db.commit()

    ids = resolve_recipient_ids(
        db, "all_users"
    )
    assert 0 not in ids
    assert -5 not in ids
    assert 100 in ids
    db.close()


def test_l_query_filters_nonpositive():
    query = build_recipient_query(
        "all_users"
    )
    sql = str(
        query.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={
                "literal_binds": True,
            },
        )
    )
    assert "> 0" in sql


# ============================================
# M: idempotency_key behavior intact
# ============================================


def test_m_idempotency_intact():
    existing_job = BroadcastJob(
        id=44,
        idempotency_key="idem-key-12345",
        template_id=1,
        audience="all_users",
        status="planned",
        template_name="Test",
        media_type="text",
        caption="Test",
        target_count=0,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="test",
    )

    db = FakeDb(
        template=make_template(),
        existing=existing_job,
    )

    payload = BroadcastJobPlanRequest(
        template_id=1,
        audience="all_users",
        reason="idempotency test",
        idempotency_key="idem-key-12345",
        confirmation="PLAN",
    )

    row, created = create_broadcast_job(
        db=db,
        owner=make_owner(),
        payload=payload,
    )
    assert created is False
    assert row.id == 44
    assert row is existing_job


# ============================================
# N: no Telegram API call during planning
# ============================================


def test_n_no_telegram_during_plan():
    db = FakeDb(template=make_template())

    with patch(
        "app.services.broadcast_jobs_service"
        ".resolve_recipient_ids",
        return_value=[100],
    ):
        payload = BroadcastJobPlanRequest(
            template_id=1,
            audience="all_users",
            reason="no telegram test",
            idempotency_key="no-tg-key-12345",
            confirmation="PLAN",
        )

        row, _ = create_broadcast_job(
            db=db,
            owner=make_owner(),
            payload=payload,
        )

        audits = [
            a
            for a in db.added
            if isinstance(a, AuditLog)
        ]
        assert len(audits) == 1
        assert (
            audits[0].details[
                "telegram_api_called"
            ]
            is False
        )
        assert (
            audits[0].action
            == "payment.broadcast_job.plan"
        )


# ============================================
# O: audit behavior intact
# ============================================


def test_o_plan_audit_intact():
    db = FakeDb(template=make_template())

    with patch(
        "app.services.broadcast_jobs_service"
        ".resolve_recipient_ids",
        return_value=[100],
    ):
        call_count = [0]

        def mock_scalar(statement):
            call_count[0] += 1
            if call_count[0] == 1:
                return None
            return 5

        db.scalar = mock_scalar

        payload = BroadcastJobPlanRequest(
            template_id=1,
            audience="package",
            audience_package_id=5,
            reason="audit test with pkg",
            idempotency_key="audit-pkg-key-1234",
            confirmation="PLAN",
        )

        row, created = create_broadcast_job(
            db=db,
            owner=make_owner(),
            payload=payload,
        )
        assert created is True

        audits = [
            a
            for a in db.added
            if isinstance(a, AuditLog)
        ]
        assert len(audits) == 1
        assert (
            audits[0].details["audience"]
            == "package"
        )
        assert (
            audits[0].details[
                "audience_package_id"
            ]
            == 5
        )
        assert (
            audits[0].details[
                "telegram_api_called"
            ]
            is False
        )


# ============================================
# P: existing jobs with old audience values
#     remain readable
# ============================================


def test_p_old_audience_values_readable():
    db, engine = make_db()
    _seed_users(db, [100])
    db.commit()

    job = BroadcastJob(
        id=10,
        idempotency_key="old-job-key-12345",
        template_id=1,
        audience="all_users",
        status="completed",
        template_name="Old Template",
        media_type="text",
        caption="old",
        target_count=1,
        sent_count=1,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="old job",
        created_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    data = serialize_broadcast_job(job)
    assert data.audience == "all_users"
    assert (
        data.audience_package_id is None
    )

    job2 = BroadcastJob(
        id=11,
        idempotency_key="old-job-key-23456",
        template_id=1,
        audience="active_members",
        status="completed",
        template_name="Old Template",
        media_type="text",
        caption="old",
        target_count=1,
        sent_count=1,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="old job",
        created_at=datetime.now(timezone.utc),
    )
    db.add(job2)
    db.commit()
    db.refresh(job2)

    data2 = serialize_broadcast_job(job2)
    assert data2.audience == "active_members"
    assert (
        data2.audience_package_id is None
    )

    db.close()


# ============================================
# SQL structure checks (PostgreSQL dialect)
# ============================================


def test_sql_package_excludes_blocked():
    query = build_recipient_query(
        "package", package_id=1
    )
    sql = str(
        query.compile(
            dialect=postgresql.dialect()
        )
    )
    assert "bot_blocklist" in sql
    assert "payment_bot_admins" in sql
    assert "vip_entitlements" in sql


def test_sql_pending_excludes_blocked():
    query = build_recipient_query("pending")
    sql = str(
        query.compile(
            dialect=postgresql.dialect()
        )
    )
    assert "bot_blocklist" in sql
    assert "payment_bot_admins" in sql
    assert "transactions" in sql


def test_sql_all_users_excludes_staff():
    query = build_recipient_query("all_users")
    sql = str(
        query.compile(
            dialect=postgresql.dialect()
        )
    )
    assert "payment_bot_admins" in sql
    assert "bot_blocklist" in sql


def test_sql_active_members_excludes_staff():
    query = build_recipient_query(
        "active_members"
    )
    sql = str(
        query.compile(
            dialect=postgresql.dialect()
        )
    )
    assert "payment_bot_admins" in sql
    assert "bot_blocklist" in sql
    assert "vip_entitlements" in sql


# ============================================
# Schema validation tests
# ============================================


def test_schema_package_requires_id():
    with pytest.raises(Exception):
        BroadcastJobPlanRequest(
            template_id=1,
            audience="package",
            audience_package_id=None,
            reason="test",
            idempotency_key="schema-test-1234",
            confirmation="PLAN",
        )


def test_schema_non_package_clears_package_id():
    req = BroadcastJobPlanRequest(
        template_id=1,
        audience="all_users",
        audience_package_id=99,
        reason="test clear",
        idempotency_key="clear-test-12345",
        confirmation="PLAN",
    )
    assert req.audience_package_id is None


def test_schema_package_valid():
    req = BroadcastJobPlanRequest(
        template_id=1,
        audience="package",
        audience_package_id=5,
        reason="test valid pkg",
        idempotency_key="valid-pkg-12345",
        confirmation="PLAN",
    )
    assert req.audience == "package"
    assert req.audience_package_id == 5


def test_schema_pending_valid():
    req = BroadcastJobPlanRequest(
        template_id=1,
        audience="pending",
        reason="test pending",
        idempotency_key="pend-test-12345",
        confirmation="PLAN",
    )
    assert req.audience == "pending"


def test_schema_invalid_audience_rejected():
    with pytest.raises(Exception):
        BroadcastJobPlanRequest(
            template_id=1,
            audience="nonexistent",
            reason="bad audience",
            idempotency_key="bad-aud-12345",
            confirmation="PLAN",
        )
