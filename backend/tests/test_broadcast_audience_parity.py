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
from pydantic import ValidationError
from sqlalchemy import (
    BigInteger,
    Enum as SAEnum,
    create_engine,
    select,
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


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(
    type_, compiler, **kw
):
    # SQLite hanya autoincrement pada
    # INTEGER PRIMARY KEY, bukan BIGINT.
    return "INTEGER"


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
        AuditLog.__table__,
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


def test_g_legacy_package_audience_rejected_for_new_plan():
    """PAY-022 write contract: audience `package` tidak lagi diterima
    untuk NEW broadcast job, sehingga jalur 404 package tidak dapat
    dicapai lewat API.
    """
    with pytest.raises(ValidationError):
        BroadcastJobPlanRequest(
            template_id=1,
            audience="package",
            audience_package_id=999,
            reason="test nonexistent pkg",
            idempotency_key="pkg-404-test-1234",
            confirmation="PLAN",
        )


def test_g_legacy_package_guard_kept_for_internal_callers():
    """Guard package-existence tetap dipertahankan di service untuk
    pemanggil internal/legacy, walau API tidak lagi dapat mencapainya.
    Payload dibangun tanpa validasi schema supaya kontrak legacy ini
    tetap teruji dan tidak diam-diam hilang.
    """
    db, engine = make_db()
    db.add(make_owner())
    db.add(make_template())
    _seed_users(db, [100])
    db.commit()

    payload = BroadcastJobPlanRequest.model_construct(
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
            owner=db.get(AdminUser, 1),
            payload=payload,
        )

    db.close()


# ============================================
# H: pending audience selects pending tx
#
# Kontrak B09B final: pending diturunkan
# langsung dari transactions.user_id dan
# tidak mensyaratkan row di tabel users.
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


def test_h_pending_without_users_row():
    db, engine = make_db()
    _seed_pending_tx(db, 777)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )
    assert ids == [777]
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
    db, engine = make_db()
    db.add(make_owner())
    db.add(make_template())
    _seed_users(db, [100])
    db.commit()

    payload = BroadcastJobPlanRequest(
        template_id=1,
        audience="all_users",
        reason="idempotency test",
        idempotency_key="idem-key-12345",
        confirmation="PLAN",
    )

    first, created_first = (
        create_broadcast_job(
            db=db,
            owner=db.get(AdminUser, 1),
            payload=payload,
        )
    )
    assert created_first is True

    row, created = create_broadcast_job(
        db=db,
        owner=db.get(AdminUser, 1),
        payload=payload,
    )
    assert created is False
    assert row.id == first.id

    db.close()


# ============================================
# N: no Telegram API call during planning
# ============================================


def test_n_no_telegram_during_plan():
    db, engine = make_db()
    db.add(make_owner())
    db.add(make_template())
    _seed_users(db, [100])
    db.commit()

    payload = BroadcastJobPlanRequest(
        template_id=1,
        audience="all_users",
        reason="no telegram test",
        idempotency_key="no-tg-key-12345",
        confirmation="PLAN",
    )

    create_broadcast_job(
        db=db,
        owner=db.get(AdminUser, 1),
        payload=payload,
    )

    audits = list(
        db.scalars(
            select(AuditLog).where(
                AuditLog.action
                == "payment.broadcast_job.plan"
            )
        ).all()
    )

    assert len(audits) == 1
    assert (
        audits[0].details[
            "telegram_api_called"
        ]
        is False
    )

    db.close()


# ============================================
# O: audit behavior intact
# ============================================


def test_o_plan_audit_intact():
    db, engine = make_db()
    db.add(make_owner())
    db.add(make_template())
    _seed_users(db, [100])
    _seed_package(db, 5, "VIP Audit")
    _seed_entitlement(db, 100, 5, "active")
    db.commit()

    payload = BroadcastJobPlanRequest(
        template_id=1,
        audience="active_members",
        reason="audit test with members",
        idempotency_key="audit-pkg-key-1234",
        confirmation="PLAN",
    )

    row, created = create_broadcast_job(
        db=db,
        owner=db.get(AdminUser, 1),
        payload=payload,
    )
    assert created is True

    audits = list(
        db.scalars(
            select(AuditLog).where(
                AuditLog.action
                == "payment.broadcast_job.plan"
            )
        ).all()
    )

    assert len(audits) == 1
    assert (
        audits[0].details["audience"]
        == "active_members"
    )
    # PAY-022: write contract baru tidak pernah menyimpan
    # audience_package_id, jadi audit tidak boleh memuatnya.
    assert (
        "audience_package_id"
        not in audits[0].details
    )
    assert (
        audits[0].details[
            "telegram_api_called"
        ]
        is False
    )

    db.close()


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
    # Sebelum PAY-022 audience `package` tanpa package id ditolak. Setelah
    # write contract baru, `package` ditolak baik dengan maupun tanpa id.
    for package_id in (None, 5):
        with pytest.raises(ValidationError):
            BroadcastJobPlanRequest(
                template_id=1,
                audience="package",
                audience_package_id=package_id,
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


def test_schema_package_audience_rejected():
    with pytest.raises(ValidationError):
        BroadcastJobPlanRequest(
            template_id=1,
            audience="package",
            audience_package_id=5,
            reason="test legacy pkg",
            idempotency_key="valid-pkg-12345",
            confirmation="PLAN",
        )


def test_schema_pending_audience_rejected():
    with pytest.raises(ValidationError):
        BroadcastJobPlanRequest(
            template_id=1,
            audience="pending",
            reason="test legacy pending",
            idempotency_key="pend-test-12345",
            confirmation="PLAN",
        )


def test_schema_active_members_accepted():
    req = BroadcastJobPlanRequest(
        template_id=1,
        audience="active_members",
        reason="test active members",
        idempotency_key="active-members-12345",
        confirmation="PLAN",
    )

    assert req.audience == "active_members"
    assert req.audience_package_id is None


def test_schema_invalid_audience_rejected():
    with pytest.raises(Exception):
        BroadcastJobPlanRequest(
            template_id=1,
            audience="nonexistent",
            reason="bad audience",
            idempotency_key="bad-aud-12345",
            confirmation="PLAN",
        )
