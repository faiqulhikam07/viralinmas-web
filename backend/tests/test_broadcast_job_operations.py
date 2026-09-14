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
from pydantic import ValidationError
from sqlalchemy import (
    BigInteger,
    create_engine,
    select,
)
from sqlalchemy.dialects import (
    postgresql,
)
from sqlalchemy.dialects.postgresql import (
    JSONB,
)
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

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
    PaymentUser,
)
from app.schemas.broadcast_jobs import (
    BroadcastJobCancelRequest,
    BroadcastJobPlanRequest,
)
from app.services import (
    broadcast_jobs_service,
)
from app.services.broadcast_jobs_service import (
    build_recipient_query,
    cancel_broadcast_job,
    create_broadcast_job,
    dispatch_broadcast_job,
)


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


def make_owner() -> AdminUser:
    return AdminUser(
        id=1,
        username="owner-test",
        password_hash="test",
        role=AdminRole.OWNER,
        is_active=True,
    )


def make_template():
    now = datetime.now(
        timezone.utc
    )

    return BroadcastTemplate(
        id=8,
        name="VIP Reminder",
        media_type=(
            BroadcastMediaType.TEXT
        ),
        file_id=None,
        caption="Private snapshot body",
        button_text="Buka",
        button_url=(
            "https://example.com/private"
        ),
        legacy_created_by=123,
        created_at=now,
        updated_at=now,
    )


def make_job():
    now = datetime.now(
        timezone.utc
    )

    return BroadcastJob(
        id=44,
        idempotency_key="job-key-1234",
        template_id=8,
        audience="all_users",
        status="planned",
        template_name="VIP Reminder",
        media_type="text",
        file_id=None,
        caption="Private snapshot body",
        button_text=None,
        button_url=None,
        target_count=3,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        reason="campaign",
        created_at=now,
        started_at=None,
        completed_at=None,
        cancelled_at=None,
    )


class _FakeUpdateResult:
    """Minimal hasil ``execute`` untuk UPDATE cancel.

    Kebijakan cancel menghitung recipient yang benar-benar
    di-skip dari ``rowcount``, jadi FakeDb harus
    menyediakannya agar kontrak counter teruji.
    """

    def __init__(self, rowcount):
        self.rowcount = rowcount


class FakeDb:
    def __init__(
        self,
        template=None,
        existing=None,
    ):
        self.template = template
        self.existing = existing

        self.added = []
        self.added_many = []

        self.commits = 0
        self.rollbacks = 0
        self.flushes = 0
        self.refreshes = 0
        self.executes = 0

        # Jumlah recipient ``planned`` yang berubah
        # menjadi ``skipped`` oleh UPDATE cancel.
        self.recipients_skipped = 0

    def scalar(self, statement):
        if self.existing is not None:
            return self.existing

        return getattr(self, "locked_job", None)

    def get(self, model, key):
        if model is BroadcastTemplate:
            return self.template

        return None

    def add(self, row):
        self.added.append(row)

    def add_all(self, rows):
        self.added_many.extend(
            rows
        )

    def flush(self):
        self.flushes += 1

        for row in self.added:
            if (
                isinstance(
                    row,
                    BroadcastJob,
                )
                and row.id is None
            ):
                row.id = 99

    def execute(self, statement):
        self.executes += 1

        return _FakeUpdateResult(
            self.recipients_skipped
        )

    def commit(self):
        self.commits += 1

    def set_locked_job(self, job):
        self.locked_job = job

    def rollback(self):
        self.rollbacks += 1

    def refresh(self, row):
        self.refreshes += 1


def test_plan_confirmation_required():
    with pytest.raises(
        ValidationError
    ):
        BroadcastJobPlanRequest(
            template_id=1,
            audience="all_users",
            reason="campaign",
            idempotency_key=(
                "request-123"
            ),
            confirmation="WRONG",
        )


def test_cancel_confirmation_required():
    with pytest.raises(
        ValidationError
    ):
        BroadcastJobCancelRequest(
            reason="cancel campaign",
            confirmation="WRONG",
        )


def test_all_users_query_excludes_blocked():
    query = build_recipient_query(
        "all_users"
    )

    sql = str(
        query.compile(
            dialect=(
                postgresql.dialect()
            )
        )
    )

    assert "bot_blocklist" in sql
    assert "vip_entitlements" not in sql


def test_active_members_query_uses_entitlement():
    query = build_recipient_query(
        "active_members"
    )

    sql = str(
        query.compile(
            dialect=(
                postgresql.dialect()
            )
        )
    )

    assert "bot_blocklist" in sql
    assert "vip_entitlements" in sql
    literal_sql = str(
        query.compile(
            dialect=postgresql.dialect(),
            compile_kwargs={
                "literal_binds": True,
            },
        )
    )

    assert "active" in literal_sql
    assert "expires_at IS NULL" in literal_sql
    assert "expires_at > now()" in literal_sql


def test_plan_snapshots_recipients_and_redacts_audit(
    monkeypatch,
):
    """Perencanaan memakai Session sungguhan.

    FakeDb tidak dapat merepresentasikan
    SAVEPOINT/transaction, sehingga test ini
    memakai SQLite in-memory agar jalur commit
    yang sebenarnya ikut teruji.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    for table in (
        AdminUser.__table__,
        AuditLog.__table__,
        PaymentUser.__table__,
        BotBlocklist.__table__,
        PaymentBotAdmin.__table__,
        BroadcastTemplate.__table__,
        BroadcastJob.__table__,
        BroadcastJobRecipient.__table__,
    ):
        table.create(
            engine,
            checkfirst=True,
        )

    db = Session(engine)

    db.add(make_owner())
    db.add(make_template())
    db.commit()

    monkeypatch.setattr(
        broadcast_jobs_service,
        "resolve_recipient_ids",
        lambda db, audience, package_id=None: [
            101,
            202,
            303,
        ],
    )

    payload = BroadcastJobPlanRequest(
        template_id=8,
        audience="all_users",
        reason="campaign plan",
        idempotency_key=(
            "unique-request-123"
        ),
        confirmation="PLAN",
    )

    row, created = (
        create_broadcast_job(
            db=db,
            owner=db.get(AdminUser, 1),
            payload=payload,
        )
    )

    assert created is True
    assert row.target_count == 3

    recipients = list(
        db.scalars(
            select(
                BroadcastJobRecipient
            ).where(
                BroadcastJobRecipient.job_id
                == row.id
            )
        ).all()
    )

    assert len(recipients) == 3
    assert sorted(
        item.user_id
        for item in recipients
    ) == [101, 202, 303]

    audits = list(
        db.scalars(
            select(AuditLog).where(
                AuditLog.action
                == "payment.broadcast_job.plan"
            )
        ).all()
    )

    assert len(audits) == 1

    audit_text = str(
        audits[0].details
    )

    assert (
        "Private snapshot body"
        not in audit_text
    )

    assert (
        "example.com/private"
        not in audit_text
    )

    assert (
        audits[0].details[
            "telegram_api_called"
        ]
        is False
    )

    db.close()


def test_duplicate_idempotency_returns_existing():
    existing = make_job()

    db = FakeDb(
        existing=existing
    )

    payload = BroadcastJobPlanRequest(
        template_id=8,
        audience="all_users",
        reason="campaign",
        idempotency_key=(
            existing.idempotency_key
        ),
        confirmation="PLAN",
    )

    row, created = (
        create_broadcast_job(
            db=db,
            owner=make_owner(),
            payload=payload,
        )
    )

    assert row is existing
    assert created is False
    assert db.commits == 0
    assert db.added == []


def test_dispatch_planned_job_requests_execution_and_audits():
    db = FakeDb()
    row = make_job()
    db.set_locked_job(row)

    updated, dispatched = dispatch_broadcast_job(
        db=db,
        owner=make_owner(),
        job=row,
        reason="send campaign",
    )

    assert dispatched is True
    assert updated.execution_requested_at is not None
    assert updated.execution_requested_by == 1
    assert db.commits == 1
    assert db.refreshes == 1

    audit = next(
        item
        for item in db.added
        if isinstance(item, AuditLog)
    )

    assert audit.details["reason"] == "send campaign"
    assert audit.details["telegram_api_called"] is False


def test_dispatch_repeated_job_is_idempotent():
    db = FakeDb()
    row = make_job()
    row.execution_requested_at = datetime.now(timezone.utc)
    row.execution_requested_by = 1
    db.set_locked_job(row)

    updated, dispatched = dispatch_broadcast_job(
        db=db,
        owner=make_owner(),
        job=row,
        reason="repeat send",
    )

    assert updated is row
    assert dispatched is False
    assert db.commits == 0
    assert db.refreshes == 0
    assert db.added == []


@pytest.mark.parametrize(
    "status",
    [
        "processing",
        "completed",
        "failed",
        "cancelled",
    ],
)
def test_dispatch_rejects_non_planned_job(status):
    db = FakeDb()
    row = make_job()
    row.status = status
    db.set_locked_job(row)

    with pytest.raises(
        broadcast_jobs_service.BroadcastJobInvalidStateError
    ):
        dispatch_broadcast_job(
            db=db,
            owner=make_owner(),
            job=row,
            reason="invalid dispatch",
        )

    assert db.commits == 0
    assert db.added == []


def test_cancel_planned_job():
    db = FakeDb()
    row = make_job()
    db.set_locked_job(row)
    db.recipients_skipped = row.target_count

    updated = cancel_broadcast_job(
        db=db,
        owner=make_owner(),
        job=row,
        reason="cancel test",
    )

    assert (
        updated.status
        == "cancelled"
    )

    assert (
        updated.skipped_count
        == updated.target_count
    )

    assert db.executes == 1
    assert db.commits == 1

    audit = next(
        item
        for item in db.added
        if isinstance(
            item,
            AuditLog,
        )
    )

    assert (
        audit.details[
            "telegram_api_called"
        ]
        is False
    )


@pytest.mark.parametrize(
    "status",
    [
        "processing",
        "completed",
        "failed",
        "cancelled",
    ],
)
def test_cancel_rejects_non_planned_job(
    status,
):
    """Fail closed: job yang sudah mulai/selesai tidak
    boleh dibatalkan, dan tidak boleh ada mutasi."""
    db = FakeDb()
    row = make_job()
    row.status = status
    db.set_locked_job(row)

    with pytest.raises(
        broadcast_jobs_service
        .BroadcastJobInvalidStateError
    ):
        cancel_broadcast_job(
            db=db,
            owner=make_owner(),
            job=row,
            reason="invalid cancel",
        )

    assert db.commits == 0
    assert db.added == []
    assert row.status == status
    assert row.cancelled_at is None


def test_cancel_counts_only_actually_skipped_recipients():
    """Counter cancel mencerminkan recipient yang
    benar-benar di-skip, bukan ``target_count`` mentah.

    DB hanya meng-update recipient ``planned``; jumlah
    itu yang dilaporkan. Recipient ``sent``/``failed``
    tidak ikut terhitung sebagai ``skipped``.
    """
    db = FakeDb()
    row = make_job()
    row.target_count = 5
    db.set_locked_job(row)

    # Hanya 3 recipient yang masih ``planned``.
    db.recipients_skipped = 3

    updated = cancel_broadcast_job(
        db=db,
        owner=make_owner(),
        job=row,
        reason="partial cancel",
    )

    assert updated.status == "cancelled"
    assert updated.skipped_count == 3
    assert updated.skipped_count != updated.target_count

    audit = next(
        item
        for item in db.added
        if isinstance(item, AuditLog)
    )

    assert audit.details["skipped_count"] == 3


def test_cancel_missing_job_raises_not_found():
    """Job hilang di antara read API dan lock cancel.

    ``scalar`` pada FakeDb mengembalikan ``None`` bila
    tidak ada ``locked_job``/``existing``.
    """
    db = FakeDb()
    row = make_job()

    with pytest.raises(
        broadcast_jobs_service
        .BroadcastJobNotFoundError
    ):
        cancel_broadcast_job(
            db=db,
            owner=make_owner(),
            job=row,
            reason="cancel missing",
        )

    assert db.commits == 0
    assert db.added == []
