"""PAY-022 — Broadcast selective parity cleanup (WEB).

Kontrak yang diuji di sini memisahkan dua hal:

1. WRITE contract baru
   - NEW broadcast job hanya menerima `all_users` dan `active_members`.
   - `pending` dan `package` ditolak (422) di boundary API.
   - Tidak ada migration: nilai audience legacy tetap ada di database
     dan tetap diterima constraint.

2. READ compatibility lama
   - Historical broadcast job `pending`/`package` tetap terbaca lewat
     list/detail, tetap dapat di-dispatch, dan recipient snapshot yang
     sudah tersimpan tetap valid (tidak di-rewrite, tidak dihapus).

Sumber kontrak Telegram Bot @ 93281f3:

- `handlers/broadcast_handler.py` hanya menerima target `all` dan `vip`
  untuk audience berbasis user; callback `package`/`pending` lama
  dijawab sebagai deprecated dan diarahkan ulang ke menu target.
- `BROADCAST_TARGET_LABELS`: `all` = "Semua User Bot",
  `vip` = "Semua User / Member VIP", `chat` = "Channel / Grup".
- `services/broadcast_service.py::get_vip_broadcast_targets()` memakai
  entitlement aktif (status active + expiry null/future), dedupe, lalu
  membuang staff.

Channel/Grup broadcast, Test ke Saya, dan premium emoji tetap
Telegram-only dan sengaja TIDAK diuji/dibuat di sini.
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
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import (
    BigInteger,
    Enum as SAEnum,
    create_engine,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.rbac import require_owner
from app.auth.session import get_current_admin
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
    BroadcastJobData,
    BroadcastJobPlanRequest,
)
from app.services.broadcast_jobs_service import (
    create_broadcast_job,
    list_broadcast_jobs,
    resolve_recipient_ids,
    serialize_broadcast_job,
)
from app.services.broadcast_worker_service import (
    claim_next_broadcast_recipient,
)


PLAN_URL = "/api/v1/payment/broadcast/jobs"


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
    # SQLite hanya autoincrement pada INTEGER PRIMARY KEY.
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


def make_session() -> Session:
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

    return Session(engine)


def make_owner(
    *,
    user_id: int = 1,
    role: AdminRole = AdminRole.OWNER,
) -> AdminUser:
    return AdminUser(
        id=user_id,
        username=(
            "pay022-owner"
            if role == AdminRole.OWNER
            else "pay022-admin"
        ),
        password_hash="local-test-only",
        role=role,
        is_active=True,
    )


def seed_template(
    db: Session,
    *,
    template_id: int = 1,
) -> None:
    db.add(
        BroadcastTemplate(
            id=template_id,
            name="PAY022 Template",
            media_type=(
                BroadcastMediaType.TEXT
            ),
            caption="PAY022 caption",
        )
    )
    db.flush()


def seed_user(
    db: Session,
    user_id: int,
) -> None:
    db.add(
        PaymentUser(
            user_id=user_id,
            first_name=f"user_{user_id}",
        )
    )
    db.flush()


def seed_blocked(
    db: Session,
    user_id: int,
) -> None:
    db.add(
        BotBlocklist(
            user_id=user_id,
            reason="pay022 block",
            is_blocked=True,
        )
    )
    db.flush()


def seed_staff(
    db: Session,
    user_id: int,
) -> None:
    db.add(
        PaymentBotAdmin(
            id=user_id,
            nama=f"staff_{user_id}",
        )
    )
    db.flush()


def seed_package(
    db: Session,
    package_id: int,
) -> None:
    db.add(
        VipPackage(
            id=package_id,
            nama=f"VIP {package_id}",
            harga=50000,
            duration_days=30,
        )
    )
    db.flush()


def seed_entitlement(
    db: Session,
    *,
    user_id: int,
    package_id: int,
    status: str = "active",
    expires_at: datetime | None = None,
) -> None:
    db.add(
        VipEntitlement(
            user_id=user_id,
            package_id=package_id,
            status=status,
            expires_at=expires_at,
        )
    )
    db.flush()


def seed_legacy_job(
    db: Session,
    *,
    job_id: int,
    audience: str,
    package_id: int | None = None,
    status: str = "planned",
    recipient_ids: tuple[int, ...] = (),
    execution_requested_at: datetime | None = None,
) -> BroadcastJob:
    """Historical row ditulis langsung, bukan lewat write contract.

    Ini merepresentasikan data yang sudah tersimpan sebelum PAY-022:
    nilai `pending`/`package` plus recipient snapshot yang sudah ada.
    """
    job = BroadcastJob(
        id=job_id,
        idempotency_key=f"legacy-pay022-{job_id}",
        template_id=1,
        audience=audience,
        audience_package_id=package_id,
        status=status,
        template_name="Legacy Template",
        media_type="text",
        caption="legacy",
        target_count=len(recipient_ids),
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="legacy job",
        created_at=datetime.now(timezone.utc),
        execution_requested_at=execution_requested_at,
    )
    db.add(job)
    db.flush()

    for user_id in recipient_ids:
        db.add(
            BroadcastJobRecipient(
                job_id=job_id,
                user_id=user_id,
                status="planned",
            )
        )

    db.flush()
    return job


def plan_body(**overrides) -> dict:
    body = {
        "template_id": 1,
        "audience": "all_users",
        "reason": "pay022 plan reason",
        "idempotency_key": "pay022-key-12345678",
        "confirmation": "PLAN",
    }
    body.update(overrides)
    return body


def make_plan_payload(**overrides) -> BroadcastJobPlanRequest:
    data = {
        "template_id": 1,
        "audience": "all_users",
        "reason": "pay022 plan reason",
        "idempotency_key": "pay022-key-12345678",
        "confirmation": "PLAN",
    }
    data.update(overrides)
    return BroadcastJobPlanRequest(**data)


class ApiHarness:
    def __init__(
        self,
        *,
        admin_role: AdminRole = AdminRole.OWNER,
    ):
        self.db = make_session()
        self.actor = make_owner(role=admin_role)
        self.db.add(self.actor)
        seed_template(self.db)
        self.db.commit()

        app.dependency_overrides[get_db] = (
            lambda: self.db
        )
        app.dependency_overrides[require_owner] = (
            lambda: self.actor
        )
        app.dependency_overrides[
            get_current_admin
        ] = (lambda: self.actor)

        self.client = TestClient(app)

    def close(self):
        app.dependency_overrides.clear()
        self.db.close()


def make_harness(
    *,
    admin_role: AdminRole = AdminRole.OWNER,
) -> ApiHarness:
    return ApiHarness(admin_role=admin_role)


# =========================================================
# 1. WRITE CONTRACT — schema
# =========================================================


@pytest.mark.parametrize(
    "audience",
    ["pending", "package"],
)
def test_schema_rejects_legacy_audience(audience):
    with pytest.raises(ValidationError):
        make_plan_payload(audience=audience)


def test_schema_rejects_legacy_package_audience_with_package_id():
    with pytest.raises(ValidationError):
        make_plan_payload(
            audience="package",
            audience_package_id=5,
        )


def test_schema_rejects_unknown_audience():
    with pytest.raises(ValidationError):
        make_plan_payload(
            audience="vip"
        )


@pytest.mark.parametrize(
    "audience",
    ["all_users", "active_members"],
)
def test_schema_accepts_new_audience(audience):
    payload = make_plan_payload(
        audience=audience
    )

    assert payload.audience == audience
    assert payload.audience_package_id is None


def test_schema_normalizes_legacy_package_id():
    payload = make_plan_payload(
        audience="all_users",
        audience_package_id=99,
    )

    assert payload.audience_package_id is None


# =========================================================
# 2. WRITE CONTRACT — HTTP
# =========================================================


@pytest.mark.parametrize(
    "audience,package_id",
    [
        ("pending", None),
        ("package", 1),
        ("package", None),
    ],
)
def test_http_plan_rejects_legacy_audience(
    audience, package_id
):
    harness = make_harness()

    try:
        response = harness.client.post(
            PLAN_URL,
            json=plan_body(
                audience=audience,
                audience_package_id=(
                    package_id
                ),
            ),
        )

        assert response.status_code == 422

        # Reject terjadi sebelum service: tidak boleh ada job
        # atau recipient yang tercipta.
        assert (
            harness.db.scalar(
                select(
                    func.count()
                ).select_from(BroadcastJob)
            )
            == 0
        )
        assert (
            harness.db.scalar(
                select(
                    func.count()
                ).select_from(
                    BroadcastJobRecipient
                )
            )
            == 0
        )

    finally:
        harness.close()


@pytest.mark.parametrize(
    "audience",
    ["all_users", "active_members"],
)
def test_http_plan_accepts_new_audience(
    audience,
):
    harness = make_harness()
    seed_user(harness.db, 1001)

    try:
        response = harness.client.post(
            PLAN_URL,
            json=plan_body(
                audience=audience
            ),
        )

        assert response.status_code == 201

        body = response.json()
        assert body["success"] is True
        assert (
            body["data"]["audience"]
            == audience
        )
        assert (
            body["data"]["audience_package_id"]
            is None
        )
        assert (
            body["data"]["status"]
            == "planned"
        )
        assert (
            body["meta"][
                "telegram_api_called"
            ]
            is False
        )

    finally:
        harness.close()


def test_http_plan_package_id_is_ignored_not_stored():
    harness = make_harness()
    seed_user(harness.db, 1001)

    try:
        response = harness.client.post(
            PLAN_URL,
            json=plan_body(
                audience="all_users",
                audience_package_id=7,
            ),
        )

        assert response.status_code == 201

        stored = harness.db.scalar(
            select(BroadcastJob)
        )
        assert stored is not None
        assert stored.audience_package_id is None

    finally:
        harness.close()


def test_service_rejects_nothing_on_new_audience_and_stores_no_package_id():
    db = make_session()
    owner = make_owner()
    db.add(owner)
    seed_template(db)
    seed_user(db, 1001)
    seed_user(db, 1002)
    seed_package(db, 5)
    seed_entitlement(
        db,
        user_id=1001,
        package_id=5,
    )
    db.commit()

    row, created = create_broadcast_job(
        db=db,
        owner=owner,
        payload=make_plan_payload(
            audience="active_members"
        ),
    )

    assert created is True
    assert row.audience == "active_members"
    assert row.audience_package_id is None
    assert row.target_count == 1

    recipients = list(
        db.scalars(
            select(
                BroadcastJobRecipient.user_id
            ).where(
                BroadcastJobRecipient.job_id
                == row.id
            )
        ).all()
    )

    assert recipients == [1001]

    db.close()


# =========================================================
# 3. ACTIVE MEMBER RESOLUTION (VIP semantic)
# =========================================================


def test_active_members_target_excludes_expired_revoked_blocked_staff():
    db = make_session()
    seed_package(db, 5)

    seed_user(db, 1001)
    seed_user(db, 1002)
    seed_user(db, 1003)
    seed_user(db, 1004)
    seed_user(db, 1005)

    # active + lifetime
    seed_entitlement(
        db,
        user_id=1001,
        package_id=5,
        expires_at=None,
    )

    # active + future expiry
    seed_entitlement(
        db,
        user_id=1002,
        package_id=5,
        expires_at=datetime.now(
            timezone.utc
        )
        + timedelta(days=10),
    )

    # active + expired expiry -> bukan member aktif
    seed_entitlement(
        db,
        user_id=1003,
        package_id=5,
        expires_at=datetime.now(
            timezone.utc
        )
        - timedelta(days=1),
    )

    # revoked -> bukan member aktif
    seed_entitlement(
        db,
        user_id=1004,
        package_id=5,
        status="revoked",
    )

    # aktif tetapi staff -> dikecualikan
    seed_entitlement(
        db,
        user_id=1005,
        package_id=5,
    )
    seed_staff(db, 1005)

    db.commit()

    ids = resolve_recipient_ids(
        db, "active_members"
    )

    assert ids == [1001, 1002]

    db.close()


def test_active_members_excludes_blocklisted_user():
    db = make_session()
    seed_package(db, 5)
    seed_user(db, 1001)
    seed_user(db, 1002)
    seed_entitlement(
        db,
        user_id=1001,
        package_id=5,
    )
    seed_entitlement(
        db,
        user_id=1002,
        package_id=5,
    )
    seed_blocked(db, 1002)
    db.commit()

    ids = resolve_recipient_ids(
        db, "active_members"
    )

    assert ids == [1001]

    db.close()


def test_active_members_deduplicates_multiple_packages():
    db = make_session()
    seed_package(db, 5)
    seed_package(db, 6)
    seed_user(db, 1001)
    seed_entitlement(
        db,
        user_id=1001,
        package_id=5,
    )
    seed_entitlement(
        db,
        user_id=1001,
        package_id=6,
    )
    db.commit()

    ids = resolve_recipient_ids(
        db, "active_members"
    )

    assert ids == [1001]

    db.close()


# =========================================================
# 4. READ COMPATIBILITY — historical legacy jobs
# =========================================================


def test_legacy_pending_and_package_jobs_remain_readable_via_http():
    harness = make_harness()

    try:
        seed_legacy_job(
            harness.db,
            job_id=901,
            audience="pending",
            recipient_ids=(201, 202),
        )
        seed_legacy_job(
            harness.db,
            job_id=902,
            audience="package",
            package_id=5,
            recipient_ids=(301,),
        )
        harness.db.commit()

        response = harness.client.get(
            PLAN_URL
        )

        assert response.status_code == 200

        rows = {
            row["id"]: row
            for row in response.json()["data"]
        }

        assert rows[901]["audience"] == "pending"
        assert (
            rows[901]["audience_package_id"]
            is None
        )
        assert rows[901]["target_count"] == 2

        assert rows[902]["audience"] == "package"
        assert (
            rows[902]["audience_package_id"]
            == 5
        )
        assert rows[902]["target_count"] == 1

    finally:
        harness.close()


def test_legacy_rows_are_not_rewritten_or_deleted():
    db = make_session()
    seed_legacy_job(
        db,
        job_id=901,
        audience="pending",
        recipient_ids=(201, 202),
    )
    seed_legacy_job(
        db,
        job_id=902,
        audience="package",
        package_id=5,
        recipient_ids=(301,),
    )
    db.commit()

    rows = list_broadcast_jobs(db)

    assert [row.audience for row in rows] == [
        "package",
        "pending",
    ]

    # Nilai legacy dan recipient snapshot tetap utuh.
    assert rows[0].audience_package_id == 5
    assert (
        db.scalar(
            select(
                func.count()
            ).select_from(
                BroadcastJobRecipient
            )
        )
        == 3
    )

    db.close()


def test_legacy_job_serialization_is_readable():
    db = make_session()
    seed_legacy_job(
        db,
        job_id=902,
        audience="package",
        package_id=5,
    )
    db.commit()

    job = db.get(BroadcastJob, 902)
    data = serialize_broadcast_job(job)

    assert isinstance(data, BroadcastJobData)
    assert data.audience == "package"
    assert data.audience_package_id == 5

    db.close()


def test_legacy_planned_job_can_still_be_dispatched():
    harness = make_harness()

    try:
        seed_legacy_job(
            harness.db,
            job_id=902,
            audience="package",
            package_id=5,
            recipient_ids=(301, 302),
        )
        harness.db.commit()

        response = harness.client.post(
            f"{PLAN_URL}/902/dispatch",
            json={
                "reason": "legacy dispatch",
                "confirmation": "SEND",
            },
        )

        assert response.status_code == 200

        body = response.json()
        assert (
            body["meta"]["dispatched"]
            is True
        )
        assert (
            body["meta"]["telegram_api_called"]
            is False
        )

        job = harness.db.get(
            BroadcastJob, 902
        )
        assert (
            job.execution_requested_at
            is not None
        )
        assert job.audience == "package"
        assert job.audience_package_id == 5

        audit = harness.db.scalar(
            select(AuditLog).where(
                AuditLog.action
                == "payment.broadcast_job.dispatch"
            )
        )
        assert audit is not None
        assert audit.resource_id == "902"

    finally:
        harness.close()


def test_legacy_recipient_snapshot_still_claimable_by_worker():
    db = make_session()
    seed_legacy_job(
        db,
        job_id=901,
        audience="pending",
        status="processing",
        recipient_ids=(201, 202),
        execution_requested_at=datetime.now(
            timezone.utc
        ),
    )
    db.commit()

    claimed = []
    for _ in range(3):
        recipient = claim_next_broadcast_recipient(
            db, job_id=901
        )

        if recipient is None:
            break

        claimed.append(recipient.user_id)

    # Snapshot lama tetap dipakai apa adanya oleh worker.
    assert claimed == [201, 202]
    assert (
        db.scalar(
            select(
                func.count()
            ).select_from(
                BroadcastJobRecipient
            ).where(
                BroadcastJobRecipient.job_id
                == 901,
                BroadcastJobRecipient.status
                == "sending",
            )
        )
        == 2
    )

    db.close()


def test_legacy_audience_derivation_still_available():
    db = make_session()
    seed_package(db, 5)
    seed_user(db, 1001)
    seed_entitlement(
        db,
        user_id=1001,
        package_id=5,
    )
    db.add(
        PaymentTransaction(
            user_id=1001,
            status="pending",
        )
    )
    db.commit()

    assert resolve_recipient_ids(
        db, "pending"
    ) == [1001]
    assert resolve_recipient_ids(
        db,
        "package",
        package_id=5,
    ) == [1001]

    db.close()


def test_legacy_idempotency_key_is_not_replayed_by_new_contract():
    harness = make_harness()

    try:
        seed_legacy_job(
            harness.db,
            job_id=901,
            audience="pending",
            recipient_ids=(201,),
        )
        harness.db.commit()

        response = harness.client.post(
            PLAN_URL,
            json=plan_body(
                audience="pending",
                idempotency_key=(
                    "legacy-pay022-901"
                ),
            ),
        )

        # Write contract baru menolak audience legacy, jadi replay
        # idempotent 200 tidak lagi terjadi untuk audience lama.
        # Job historis tidak berubah dan tidak ada job kedua.
        assert response.status_code == 422

        assert (
            harness.db.scalar(
                select(
                    func.count()
                ).select_from(BroadcastJob)
            )
            == 1
        )
        assert (
            harness.db.get(
                BroadcastJob, 901
            ).audience
            == "pending"
        )

    finally:
        harness.close()


# =========================================================
# 5. DATABASE CONSTRAINT — no destructive migration
# =========================================================


def test_db_constraint_still_accepts_legacy_audience_values():
    db = make_session()
    seed_template(db)
    seed_package(db, 5)

    # Legacy values diterima constraint yang ada.
    seed_legacy_job(
        db,
        job_id=901,
        audience="pending",
    )
    seed_legacy_job(
        db,
        job_id=902,
        audience="package",
        package_id=5,
    )
    seed_legacy_job(
        db,
        job_id=903,
        audience="all_users",
    )
    seed_legacy_job(
        db,
        job_id=904,
        audience="active_members",
    )
    db.commit()

    stored = set(
        db.scalars(
            select(BroadcastJob.audience)
        ).all()
    )

    assert stored == {
        "pending",
        "package",
        "all_users",
        "active_members",
    }

    db.close()


def test_db_constraint_still_rejects_package_without_package_id():
    db = make_session()
    seed_template(db)

    with pytest.raises(IntegrityError):
        seed_legacy_job(
            db,
            job_id=905,
            audience="package",
            package_id=None,
        )
        db.commit()

    db.rollback()
    db.close()


def test_db_constraint_still_rejects_unknown_audience():
    db = make_session()
    seed_template(db)

    with pytest.raises(IntegrityError):
        seed_legacy_job(
            db,
            job_id=906,
            audience="vip",
        )
        db.commit()

    db.rollback()
    db.close()


# =========================================================
# 6. AUDIT — new plans
# =========================================================


@pytest.mark.parametrize(
    "audience",
    ["all_users", "active_members"],
)
def test_plan_audit_is_minimal_and_telegram_free(
    audience,
):
    harness = make_harness()
    seed_user(harness.db, 1001)

    try:
        response = harness.client.post(
            PLAN_URL,
            json=plan_body(
                audience=audience
            ),
        )
        assert response.status_code == 201

        audit = harness.db.scalar(
            select(AuditLog).where(
                AuditLog.action
                == "payment.broadcast_job.plan"
            )
        )

        assert audit is not None
        assert (
            audit.admin_user_id
            == harness.actor.id
        )
        assert (
            audit.resource_type
            == "broadcast_job"
        )
        assert (
            audit.details["audience"]
            == audience
        )
        assert (
            "audience_package_id"
            not in audit.details
        )
        assert (
            audit.details[
                "telegram_api_called"
            ]
            is False
        )
        assert set(audit.details) == {
            "audience",
            "target_count",
            "reason",
            "telegram_api_called",
        }

    finally:
        harness.close()


# =========================================================
# 7. RBAC — unchanged canonical contract
# =========================================================


def test_admin_cannot_plan_broadcast_job():
    harness = ApiHarness(
        admin_role=AdminRole.ADMIN
    )

    try:
        # require_owner di-override cleared: pakai RBAC nyata.
        app.dependency_overrides.pop(
            require_owner, None
        )

        response = harness.client.post(
            PLAN_URL,
            json=plan_body(),
        )

        assert response.status_code == 403

        assert (
            harness.db.scalar(
                select(
                    func.count()
                ).select_from(BroadcastJob)
            )
            == 0
        )

    finally:
        harness.close()


def test_admin_cannot_read_broadcast_jobs():
    harness = ApiHarness(
        admin_role=AdminRole.ADMIN
    )

    try:
        app.dependency_overrides.pop(
            require_owner, None
        )

        response = harness.client.get(
            PLAN_URL
        )

        assert response.status_code == 403

    finally:
        harness.close()
