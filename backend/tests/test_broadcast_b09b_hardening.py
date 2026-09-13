"""B09B corrective hardening tests (unit / API level).

Scope of THIS file:

1. Real HTTP contract of POST /payment/broadcast/jobs
   via FastAPI TestClient:
     - new job                      -> 201
     - compatible idempotent replay -> 200
     - incompatible replay          -> 409
2. Pending audience contract derived directly from
   transactions.user_id (no users row required).
3. Idempotency replay/conflict decisions against a
   real SQLAlchemy session (SQLite).
4. Savepoint recovery: session stays usable after a
   unique-key collision is handled.
5. Audience compatibility for legacy values.

Explicitly NOT in this file:

- Concurrency between two real database sessions.
- Real DB CHECK constraint enforcement.
- Alembic downgrade guard rehearsal.
- Blocklist persistence across commit/reload.

Those require real PostgreSQL and live in
tests/test_broadcast_b09b_postgres.py. Nothing here
should be read as proof of concurrency safety.
"""

import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

from datetime import (
    datetime,
    timezone,
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import (
    BigInteger,
    Enum as SAEnum,
    create_engine,
    func,
    select,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.ext.compiler import compiles

from app.auth.rbac import require_owner
from app.db.session import get_db
from app.main import app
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
    BroadcastIdempotencyConflictError,
    build_recipient_query,
    create_broadcast_job,
    resolve_recipient_ids,
    serialize_broadcast_job,
)
from app.services.broadcast_worker_service import (
    claim_next_broadcast_recipient,
    mark_broadcast_recipient_skipped,
    process_broadcast_recipient,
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
    # Hanya untuk test lokal; PostgreSQL
    # tetap memakai BIGINT sesungguhnya.
    return "INTEGER"


TABLES = [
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


def make_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    for table in TABLES:
        table.create(
            engine,
            checkfirst=True,
        )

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


def _seed_package(
    db, pkg_id, name="VIP Test"
):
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


def make_template(
    template_id=1,
    name="Test Template",
):
    return BroadcastTemplate(
        id=template_id,
        name=name,
        media_type=(
            BroadcastMediaType.TEXT
        ),
        caption="Test caption",
    )


def make_owner():
    return AdminUser(
        id=1,
        username="test-owner",
        password_hash="local-test-only",
        role=AdminRole.OWNER,
        is_active=True,
    )


def make_plan_payload(**overrides):
    data = dict(
        template_id=1,
        audience="all_users",
        reason="b09b hardening reason",
        idempotency_key="b09b-key-12345678",
        confirmation="PLAN",
    )
    data.update(overrides)
    return BroadcastJobPlanRequest(**data)


# =========================================
# 1. REAL HTTP CONTRACT (TestClient)
#    201 / 200 / 409
# =========================================


PLAN_URL = (
    "/api/v1/payment/broadcast/jobs"
)


def _api_body(**overrides):
    body = {
        "template_id": 1,
        "audience": "all_users",
        "reason": "http contract reason",
        "idempotency_key": (
            "http-contract-12345678"
        ),
        "confirmation": "PLAN",
    }
    body.update(overrides)
    return body


class _ApiHarness:
    def __init__(self):
        self.db, self.engine = make_db()

        owner = make_owner()
        self.db.add(owner)
        self.db.add(make_template())
        _seed_users(
            self.db, [1001, 1002]
        )
        self.db.commit()

        self.owner = owner

        app.dependency_overrides[
            get_db
        ] = lambda: self.db

        app.dependency_overrides[
            require_owner
        ] = lambda: owner

        self.client = TestClient(app)

    def close(self):
        app.dependency_overrides.clear()
        self.db.close()


@pytest.fixture
def api():
    harness = _ApiHarness()
    try:
        yield harness
    finally:
        harness.close()


def test_http_new_job_returns_201(api):
    response = api.client.post(
        PLAN_URL,
        json=_api_body(),
    )

    assert response.status_code == 201

    body = response.json()
    assert body["success"] is True
    assert body["meta"]["created"] is True
    assert (
        body["meta"][
            "telegram_api_called"
        ]
        is False
    )
    assert (
        body["data"]["status"]
        == "planned"
    )


def test_http_compatible_replay_returns_200(
    api,
):
    first = api.client.post(
        PLAN_URL,
        json=_api_body(),
    )
    assert first.status_code == 201
    first_id = first.json()["data"]["id"]

    replay = api.client.post(
        PLAN_URL,
        json=_api_body(),
    )

    assert replay.status_code == 200

    body = replay.json()
    assert body["meta"]["created"] is False
    assert (
        body["data"]["id"] == first_id
    )

    # Replay tidak boleh membuat job kedua.
    total = api.db.scalar(
        select(
            func.count()
        ).select_from(BroadcastJob)
    )
    assert total == 1


def test_http_incompatible_replay_returns_409(
    api,
):
    first = api.client.post(
        PLAN_URL,
        json=_api_body(),
    )
    assert first.status_code == 201

    conflict = api.client.post(
        PLAN_URL,
        json=_api_body(
            audience="active_members"
        ),
    )

    assert conflict.status_code == 409
    assert (
        "Idempotency key"
        in conflict.json()["detail"]
    )

    total = api.db.scalar(
        select(
            func.count()
        ).select_from(BroadcastJob)
    )
    assert total == 1


def test_http_replay_with_different_reason_conflicts(
    api,
):
    assert (
        api.client.post(
            PLAN_URL, json=_api_body()
        ).status_code
        == 201
    )

    conflict = api.client.post(
        PLAN_URL,
        json=_api_body(
            reason="different reason text"
        ),
    )

    assert conflict.status_code == 409


def test_http_openapi_declares_200_and_409():
    schema = app.openapi()
    responses = schema["paths"][
        "/api/v1/payment/broadcast/jobs"
    ]["post"]["responses"]

    assert "201" in responses
    assert "200" in responses
    assert "409" in responses


# =========================================
# 2. PENDING AUDIENCE CONTRACT
#    derived from transactions.user_id
# =========================================


def test_pending_does_not_require_users_row():
    """Kontrak baru: pending tidak lagi bergantung
    pada keberadaan row di tabel users."""
    db, _ = make_db()

    # Sengaja TIDAK menyeed PaymentUser.
    _seed_pending_tx(db, 300)
    _seed_pending_tx(db, 301)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )

    assert ids == [300, 301]

    db.close()


def test_pending_ignores_users_only_rows():
    db, _ = make_db()

    _seed_users(db, [100, 200])
    _seed_pending_tx(db, 300)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )

    assert ids == [300]
    assert 100 not in ids
    assert 200 not in ids

    db.close()


def test_pending_excludes_null_user_id():
    db, _ = make_db()

    db.add(
        PaymentTransaction(
            user_id=None,
            status="pending",
        )
    )
    _seed_pending_tx(db, 300)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )

    assert ids == [300]
    assert None not in ids

    db.close()


def test_pending_excludes_nonpositive_user_id():
    db, _ = make_db()

    _seed_pending_tx(db, 0)
    _seed_pending_tx(db, -5)
    _seed_pending_tx(db, 300)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )

    assert ids == [300]

    db.close()


def test_pending_excludes_non_pending_status():
    db, _ = make_db()

    db.add(
        PaymentTransaction(
            user_id=400,
            status="approved",
        )
    )
    db.add(
        PaymentTransaction(
            user_id=401,
            status="rejected",
        )
    )
    _seed_pending_tx(db, 300)
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )

    assert ids == [300]

    db.close()


def test_pending_excludes_blocklist():
    db, _ = make_db()

    _seed_pending_tx(db, 300)
    _seed_pending_tx(db, 301)
    _seed_blocked(db, [301])
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )

    assert ids == [300]

    db.close()


def test_pending_excludes_payment_bot_admin_staff():
    db, _ = make_db()

    _seed_pending_tx(db, 300)
    _seed_pending_tx(db, 301)
    _seed_bot_admin(db, [301])
    db.commit()

    ids = resolve_recipient_ids(
        db, "pending"
    )

    assert ids == [300]

    db.close()


def test_pending_sql_selects_transactions_and_is_distinct():
    """DISTINCT wajib ada di SQL.

    Duplikat pending per user saat ini juga dicegah
    oleh partial unique index
    ux_transactions_one_active_per_user, sehingga
    duplikat tidak dapat dibuat lewat DB. DISTINCT
    tetap dipertahankan sebagai pertahanan berlapis.
    """
    sql = str(
        build_recipient_query(
            "pending"
        ).compile(
            dialect=postgresql.dialect(),
            compile_kwargs={
                "literal_binds": True,
            },
        )
    )

    assert "DISTINCT" in sql
    assert "FROM transactions" in sql
    assert "bot_blocklist" in sql
    assert "payment_bot_admins" in sql
    assert "IS NOT NULL" in sql
    assert "> 0" in sql

    # Tidak boleh lagi bergantung pada tabel users.
    assert "FROM users" not in sql


def test_pending_sql_has_no_legacy_json_dependency():
    sql = str(
        build_recipient_query(
            "pending"
        ).compile(
            dialect=postgresql.dialect(),
            compile_kwargs={
                "literal_binds": True,
            },
        )
    )

    for legacy in (
        "payment_runtime_state",
        "rejoin_pending",
        "jsonb",
        "->>",
    ):
        assert legacy not in sql.lower()


# =========================================
# 3. IDEMPOTENCY DECISIONS (real session)
# =========================================


def _seed_plan_fixtures(db):
    db.add(make_owner())
    db.add(make_template())
    _seed_users(db, [1001, 1002])
    _seed_package(db, 1)
    _seed_package(db, 2, "VIP B")
    db.commit()


def test_same_key_same_payload_replays_existing_row():
    db, _ = make_db()
    _seed_plan_fixtures(db)
    owner = db.get(AdminUser, 1)

    first, created_first = (
        create_broadcast_job(
            db=db,
            owner=owner,
            payload=make_plan_payload(),
        )
    )
    assert created_first is True

    second, created_second = (
        create_broadcast_job(
            db=db,
            owner=owner,
            payload=make_plan_payload(),
        )
    )

    assert created_second is False
    assert second.id == first.id

    assert (
        db.scalar(
            select(
                func.count()
            ).select_from(BroadcastJob)
        )
        == 1
    )

    db.close()


@pytest.mark.parametrize(
    "override",
    [
        {"audience": "active_members"},
        {"template_id": 2},
        {"reason": "another reason here"},
        {
            "audience": "package",
            "audience_package_id": 1,
        },
    ],
)
def test_same_key_different_payload_raises_conflict(
    override,
):
    db, _ = make_db()
    _seed_plan_fixtures(db)
    db.add(
        make_template(
            template_id=2,
            name="Second Template",
        )
    )
    db.commit()
    owner = db.get(AdminUser, 1)

    create_broadcast_job(
        db=db,
        owner=owner,
        payload=make_plan_payload(),
    )

    with pytest.raises(
        BroadcastIdempotencyConflictError
    ):
        create_broadcast_job(
            db=db,
            owner=owner,
            payload=make_plan_payload(
                **override
            ),
        )

    assert (
        db.scalar(
            select(
                func.count()
            ).select_from(BroadcastJob)
        )
        == 1
    )

    db.close()


def test_package_conflict_detects_different_package_id():
    db, _ = make_db()
    _seed_plan_fixtures(db)
    owner = db.get(AdminUser, 1)

    create_broadcast_job(
        db=db,
        owner=owner,
        payload=make_plan_payload(
            audience="package",
            audience_package_id=1,
        ),
    )

    with pytest.raises(
        BroadcastIdempotencyConflictError
    ):
        create_broadcast_job(
            db=db,
            owner=owner,
            payload=make_plan_payload(
                audience="package",
                audience_package_id=2,
            ),
        )

    db.close()


def test_plan_writes_single_audit_without_telegram_call():
    db, _ = make_db()
    _seed_plan_fixtures(db)
    owner = db.get(AdminUser, 1)

    create_broadcast_job(
        db=db,
        owner=owner,
        payload=make_plan_payload(),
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


# =========================================
# 4. SAVEPOINT RECOVERY (single session)
#     unit-level, NOT a concurrency test
# =========================================


def test_session_usable_after_unique_collision_savepoint():
    """Unique collision di dalam SAVEPOINT tidak
    boleh membunuh session pemanggil.

    Ini unit-level, bukan bukti concurrency.
    Bukti concurrency ada di
    tests/test_broadcast_b09b_postgres.py.
    """
    db, _ = make_db()
    _seed_plan_fixtures(db)
    owner = db.get(AdminUser, 1)

    winner, _ = create_broadcast_job(
        db=db,
        owner=owner,
        payload=make_plan_payload(),
    )

    duplicate = BroadcastJob(
        idempotency_key=(
            winner.idempotency_key
        ),
        template_id=1,
        audience="all_users",
        status="planned",
        template_name="Test Template",
        media_type="text",
        caption="Test caption",
        target_count=0,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=owner.id,
        reason="collision probe",
    )

    with pytest.raises(IntegrityError):
        with db.begin_nested():
            db.add(duplicate)
            db.flush()

    # Session tetap dapat dipakai membaca.
    assert (
        db.scalar(
            select(
                func.count()
            ).select_from(BroadcastJob)
        )
        == 1
    )

    # Dan tetap dapat menulis + commit.
    survivor, created = (
        create_broadcast_job(
            db=db,
            owner=owner,
            payload=make_plan_payload(
                idempotency_key=(
                    "b09b-after-collision-1"
                ),
            ),
        )
    )

    assert created is True
    assert survivor.id != winner.id
    assert (
        db.scalar(
            select(
                func.count()
            ).select_from(BroadcastJob)
        )
        == 2
    )

    db.close()


# =========================================
# 5. LEGACY AUDIENCE COMPATIBILITY
# =========================================


def test_all_users_audience_unchanged():
    db, _ = make_db()
    _seed_users(db, [100, 200, 300])
    db.commit()

    assert resolve_recipient_ids(
        db, "all_users"
    ) == [100, 200, 300]

    db.close()


def test_active_members_audience_unchanged():
    db, _ = make_db()
    _seed_users(db, [100, 200])
    _seed_package(db, 1)
    _seed_entitlement(
        db, 100, 1, "active"
    )
    _seed_entitlement(
        db, 200, 1, "revoked"
    )
    db.commit()

    assert resolve_recipient_ids(
        db, "active_members"
    ) == [100]

    db.close()


def test_package_audience_selects_active_only():
    db, _ = make_db()
    _seed_users(db, [100, 200, 300])
    _seed_package(db, 1, "VIP A")
    _seed_package(db, 2, "VIP B")
    _seed_entitlement(
        db, 100, 1, "active"
    )
    _seed_entitlement(
        db, 200, 1, "revoked"
    )
    _seed_entitlement(
        db, 300, 2, "active"
    )
    db.commit()

    assert resolve_recipient_ids(
        db, "package", package_id=1
    ) == [100]

    db.close()


def test_all_users_filters_nonpositive_ids():
    db, _ = make_db()
    _seed_users(db, [100, 0, -5])
    db.commit()

    ids = resolve_recipient_ids(
        db, "all_users"
    )

    assert ids == [100]

    db.close()


def test_legacy_audience_rows_remain_serializable():
    db, _ = make_db()

    for job_id, audience in (
        (10, "all_users"),
        (11, "active_members"),
    ):
        db.add(
            BroadcastJob(
                id=job_id,
                idempotency_key=(
                    f"legacy-key-{job_id}"
                ),
                template_id=1,
                audience=audience,
                status="completed",
                template_name="Old",
                media_type="text",
                caption="old",
                target_count=1,
                sent_count=1,
                failed_count=0,
                skipped_count=0,
                created_by=1,
                reason="legacy job",
                created_at=datetime.now(
                    timezone.utc
                ),
            )
        )
    db.commit()

    for job_id, audience in (
        (10, "all_users"),
        (11, "active_members"),
    ):
        data = serialize_broadcast_job(
            db.get(BroadcastJob, job_id)
        )
        assert data.audience == audience
        assert (
            data.audience_package_id
            is None
        )

    db.close()


# =========================================
# 6. SCHEMA VALIDATION
# =========================================


def test_schema_package_requires_package_id():
    from pydantic import ValidationError

    with pytest.raises(
        ValidationError
    ):
        make_plan_payload(
            audience="package"
        )


def test_schema_non_package_clears_package_id():
    payload = make_plan_payload(
        audience="all_users",
        audience_package_id=99,
    )

    assert (
        payload.audience_package_id
        is None
    )


def test_schema_rejects_unknown_audience():
    from pydantic import ValidationError

    with pytest.raises(
        ValidationError
    ):
        make_plan_payload(
            audience="nonexistent"
        )


# =========================================
# 7. BLOCKLIST SKIP (single session)
#     persistence proof lives in the
#     PostgreSQL test module
# =========================================


def test_blocklisted_recipient_skipped_without_telegram_call(
    monkeypatch,
):
    db, _ = make_db()

    job = BroadcastJob(
        id=1,
        idempotency_key="blk-job-12345678",
        template_id=1,
        audience="all_users",
        status="processing",
        template_name="Test",
        media_type="text",
        caption="Hello",
        target_count=1,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="block test",
        execution_requested_by=1,
        execution_requested_at=(
            datetime.now(timezone.utc)
        ),
    )

    db.add(job)
    db.add(
        BroadcastJobRecipient(
            id=1,
            job_id=1,
            user_id=500,
            status="planned",
        )
    )
    db.commit()

    _seed_blocked(db, [500])
    db.commit()

    telegram_calls = []

    monkeypatch.setattr(
        "app.services."
        "broadcast_worker_service"
        ".send_broadcast_snapshot",
        lambda **kwargs: (
            telegram_calls.append(kwargs)
            or {
                "ok": True,
                "message_id": 1,
            }
        ),
    )

    claimed = (
        claim_next_broadcast_recipient(
            db, job_id=job.id
        )
    )
    assert claimed is not None

    result = process_broadcast_recipient(
        db=db,
        client=None,
        job=job,
        recipient=claimed,
        max_attempts=1,
        retry_base_seconds=1,
    )

    assert result is False
    assert claimed.status == "skipped"
    assert (
        "BLOCKED_BEFORE_SEND"
        in claimed.last_error
    )
    assert telegram_calls == []

    db.close()


def test_mark_skipped_sets_status_and_reason():
    db, _ = make_db()

    recipient = BroadcastJobRecipient(
        id=1,
        job_id=1,
        user_id=100,
        status="sending",
    )
    db.add(recipient)
    db.commit()

    mark_broadcast_recipient_skipped(
        recipient=recipient,
        reason="test skip",
    )

    assert recipient.status == "skipped"
    assert (
        recipient.last_error
        == "test skip"
    )
    assert recipient.sent_at is None

    db.close()
