from datetime import datetime, timezone
import os

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "sqlite+pysqlite:///:memory:",
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import JSON, create_engine, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.password import hash_password
from app.auth.rbac import require_owner
from app.db.session import get_db
from app.main import app
from app.models import (
    AdminLoginAttempt,
    AdminRole,
    AdminUser,
    AuditLog,
    BroadcastJob,
    BroadcastJobRecipient,
)


OWNER_PASSWORD = "SyntheticOwnerReauth12345!"
OWNER_PASSWORD_HASH = hash_password(OWNER_PASSWORD)


@compiles(JSONB, "sqlite")
def _compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


def make_test_session() -> Session:
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    AdminUser.__table__.create(engine)
    AuditLog.__table__.create(engine)
    BroadcastJob.__table__.create(engine)
    BroadcastJobRecipient.__table__.create(
        engine
    )
    AdminLoginAttempt.__table__.create(engine)

    return Session(engine)


def make_admin_user(*, user_id: int = 1, role: AdminRole = AdminRole.OWNER) -> AdminUser:
    return AdminUser(
        id=user_id,
        username="test-owner" if role == AdminRole.OWNER else "test-admin",
        password_hash=OWNER_PASSWORD_HASH,
        role=role,
        is_active=True,
    )


def make_job(
    *,
    job_id: int = 1,
    status: str = "planned",
    execution_requested_at: datetime | None = None,
    execution_requested_by: int | None = None,
) -> BroadcastJob:
    return BroadcastJob(
        id=job_id,
        idempotency_key=f"broadcast-job-{job_id}",
        template_id=1,
        audience="all_users",
        status=status,
        template_name="Test Template",
        media_type="text",
        file_id=None,
        caption="Broadcast message caption",
        button_text=None,
        button_url=None,
        target_count=10,
        sent_count=0,
        failed_count=0,
        skipped_count=0,
        created_by=1,
        execution_requested_by=execution_requested_by,
        reason="Test broadcast campaign",
        created_at=datetime.now(timezone.utc),
        execution_requested_at=execution_requested_at,
    )


def test_dispatch_api_success():
    with make_test_session() as db:
        owner = make_admin_user(role=AdminRole.OWNER)
        db.add(owner)
        job = make_job(job_id=1, status="planned")
        db.add(job)
        db.commit()

        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[require_owner] = lambda: owner

        try:
            client = TestClient(app)
            response = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "Broadcast campaign promo VIP",
                    "confirmation": "SEND",
                    "owner_password": OWNER_PASSWORD,
                },
            )

            assert response.status_code == 200
            body = response.json()
            assert body["success"] is True
            assert body["data"]["id"] == 1
            assert body["data"]["status"] == "planned"
            assert body["data"]["execution_requested_by"] == owner.id
            assert body["data"]["execution_requested_at"] is not None
            assert body["meta"]["dispatched"] is True
            assert body["meta"]["telegram_api_called"] is False

            # Verify audit log was created
            audit = db.scalar(
                select(AuditLog).where(
                    AuditLog.action == "payment.broadcast_job.dispatch"
                )
            )
            assert audit is not None
            assert audit.admin_user_id == owner.id
            assert audit.resource_id == "1"
            assert audit.details["telegram_api_called"] is False
            assert audit.details["reason"] == "Broadcast campaign promo VIP"

        finally:
            app.dependency_overrides.clear()


def test_dispatch_api_idempotent():
    with make_test_session() as db:
        owner = make_admin_user(role=AdminRole.OWNER)
        db.add(owner)
        job = make_job(job_id=1, status="planned")
        db.add(job)
        db.commit()

        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[require_owner] = lambda: owner

        try:
            client = TestClient(app)

            # First dispatch: dispatched is True
            r1 = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "First dispatch",
                    "confirmation": "SEND",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert r1.status_code == 200
            assert r1.json()["meta"]["dispatched"] is True

            # Second dispatch: idempotent, dispatched is False
            r2 = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "Repeat dispatch",
                    "confirmation": "SEND",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert r2.status_code == 200
            assert r2.json()["meta"]["dispatched"] is False
            assert r2.json()["meta"]["telegram_api_called"] is False

        finally:
            app.dependency_overrides.clear()


def test_dispatch_api_case_insensitive_send_confirmation():
    with make_test_session() as db:
        owner = make_admin_user(role=AdminRole.OWNER)
        db.add(owner)
        job = make_job(job_id=2, status="planned")
        db.add(job)
        db.commit()

        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[require_owner] = lambda: owner

        try:
            client = TestClient(app)
            response = client.post(
                "/api/v1/payment/broadcast/jobs/2/dispatch",
                json={
                    "reason": "Valid reason",
                    "confirmation": "send",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert response.status_code == 200
            assert response.json()["meta"]["dispatched"] is True

        finally:
            app.dependency_overrides.clear()


def test_dispatch_api_validation_errors():
    with make_test_session() as db:
        owner = make_admin_user(role=AdminRole.OWNER)
        db.add(owner)
        job = make_job(job_id=1, status="planned")
        db.add(job)
        db.commit()

        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[require_owner] = lambda: owner

        try:
            client = TestClient(app)

            # Invalid confirmation word
            r1 = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "Valid reason",
                    "confirmation": "PLAN",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert r1.status_code == 422

            # Reason too short (< 3 chars)
            r2 = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "no",
                    "confirmation": "SEND",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert r2.status_code == 422

            # Missing confirmation
            r3 = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "Valid reason without confirmation",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert r3.status_code == 422

        finally:
            app.dependency_overrides.clear()


def test_dispatch_api_unauthorized_non_owner():
    with make_test_session() as db:
        admin = make_admin_user(user_id=2, role=AdminRole.ADMIN)
        db.add(admin)
        job = make_job(job_id=1, status="planned")
        db.add(job)
        db.commit()

        app.dependency_overrides[get_db] = lambda: db
        # If user is admin (not owner), require_owner raises 403
        from app.auth.session import get_current_admin
        app.dependency_overrides[get_current_admin] = lambda: admin

        try:
            client = TestClient(app)
            response = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "Dispatch attempt by non-owner",
                    "confirmation": "SEND",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert response.status_code == 403
            assert response.json()["detail"] == "Akses hanya untuk OWNER."

        finally:
            app.dependency_overrides.clear()


def test_dispatch_api_job_not_found():
    with make_test_session() as db:
        owner = make_admin_user(role=AdminRole.OWNER)
        db.add(owner)
        db.commit()

        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[require_owner] = lambda: owner

        try:
            client = TestClient(app)
            response = client.post(
                "/api/v1/payment/broadcast/jobs/99999/dispatch",
                json={
                    "reason": "Non-existent job",
                    "confirmation": "SEND",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert response.status_code == 404
            assert response.json()["detail"] == "Broadcast job tidak ditemukan."

        finally:
            app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "invalid_status",
    [
        "processing",
        "completed",
        "failed",
        "cancelled",
    ],
)
def test_dispatch_api_rejects_invalid_status(invalid_status: str):
    with make_test_session() as db:
        owner = make_admin_user(role=AdminRole.OWNER)
        db.add(owner)
        job = make_job(job_id=1, status=invalid_status)
        db.add(job)
        db.commit()

        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[require_owner] = lambda: owner

        try:
            client = TestClient(app)
            response = client.post(
                "/api/v1/payment/broadcast/jobs/1/dispatch",
                json={
                    "reason": "Dispatch invalid status job",
                    "confirmation": "SEND",
                    "owner_password": OWNER_PASSWORD,
                },
            )
            assert response.status_code == 409
            assert "Hanya broadcast job PLANNED yang dapat dikirim" in response.json()["detail"]

        finally:
            app.dependency_overrides.clear()


CANCEL_URL = (
    "/api/v1/payment/broadcast/jobs"
    "/1/cancel"
)


def test_cancel_api_planned_job_returns_200():
    with make_test_session() as db:
        owner = make_admin_user(
            role=AdminRole.OWNER
        )
        db.add(owner)

        db.add(
            make_job(
                job_id=1, status="planned"
            )
        )

        db.add_all(
            [
                BroadcastJobRecipient(
                    id=1,
                    job_id=1,
                    user_id=101,
                    status="planned",
                ),
                BroadcastJobRecipient(
                    id=2,
                    job_id=1,
                    user_id=102,
                    status="planned",
                ),
            ]
        )

        db.commit()

        app.dependency_overrides[get_db] = (
            lambda: db
        )
        app.dependency_overrides[
            require_owner
        ] = lambda: owner

        try:
            client = TestClient(app)

            response = client.post(
                CANCEL_URL,
                json={
                    "reason": (
                        "cancel planned campaign"
                    ),
                    "confirmation": "CANCEL",
                    "owner_password": OWNER_PASSWORD,
                },
            )

            assert response.status_code == 200

            body = response.json()

            assert (
                body["data"]["status"]
                == "cancelled"
            )
            assert (
                body["data"]["skipped_count"]
                == 2
            )
            assert (
                body["meta"][
                    "telegram_api_called"
                ]
                is False
            )

            audit = db.scalar(
                select(AuditLog).where(
                    AuditLog.action
                    == (
                        "payment.broadcast_job."
                        "cancel"
                    )
                )
            )

            assert audit is not None
            assert (
                audit.details[
                    "telegram_api_called"
                ]
                is False
            )
            assert (
                audit.details["skipped_count"]
                == 2
            )

        finally:
            app.dependency_overrides.clear()


@pytest.mark.parametrize(
    "invalid_status",
    [
        "processing",
        "completed",
        "failed",
        "cancelled",
    ],
)
def test_cancel_api_rejects_invalid_status(
    invalid_status: str,
):
    """Cancel only applies to a job that has not started.

    ``processing`` and terminal states must fail closed
    with 409 and no recipient mutation, so a live worker
    run can never be silently overwritten by a cancel.
    """
    with make_test_session() as db:
        owner = make_admin_user(
            role=AdminRole.OWNER
        )
        db.add(owner)

        db.add(
            make_job(
                job_id=1,
                status=invalid_status,
            )
        )

        recipient = BroadcastJobRecipient(
            id=1,
            job_id=1,
            user_id=101,
            status="planned",
        )

        db.add(recipient)
        db.commit()

        app.dependency_overrides[get_db] = (
            lambda: db
        )
        app.dependency_overrides[
            require_owner
        ] = lambda: owner

        try:
            client = TestClient(app)

            response = client.post(
                CANCEL_URL,
                json={
                    "reason": (
                        "cancel invalid status job"
                    ),
                    "confirmation": "CANCEL",
                    "owner_password": OWNER_PASSWORD,
                },
            )

            assert response.status_code == 409
            assert (
                "Hanya broadcast job PLANNED"
                in response.json()["detail"]
            )

            db.expire_all()

            stored = db.get(
                BroadcastJob, 1
            )

            assert stored.status == invalid_status

            stored_recipient = db.get(
                BroadcastJobRecipient, 1
            )

            assert (
                stored_recipient.status
                == "planned"
            )

        finally:
            app.dependency_overrides.clear()


def test_cancel_api_job_not_found():
    with make_test_session() as db:
        owner = make_admin_user(
            role=AdminRole.OWNER
        )
        db.add(owner)
        db.commit()

        app.dependency_overrides[get_db] = (
            lambda: db
        )
        app.dependency_overrides[
            require_owner
        ] = lambda: owner

        try:
            client = TestClient(app)

            response = client.post(
                "/api/v1/payment/broadcast/jobs"
                "/99999/cancel",
                json={
                    "reason": (
                        "cancel missing job"
                    ),
                    "confirmation": "CANCEL",
                    "owner_password": OWNER_PASSWORD,
                },
            )

            assert response.status_code == 404
            assert (
                response.json()["detail"]
                == (
                    "Broadcast job "
                    "tidak ditemukan."
                )
            )

        finally:
            app.dependency_overrides.clear()
